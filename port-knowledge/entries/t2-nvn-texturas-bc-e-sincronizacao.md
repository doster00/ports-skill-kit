# Carregador T2/NextOS (NVN → GLES): texturas BC sumindo e lentidão por sincronização

Escopo: jogos de Switch NVN rodando sobre o carregador T2 do fonte GPL3 do 20XX/NextOS (o mesmo do Infernax),
no R36S (RK3326, Mali-G31 r13p0, 1 GB). Medido no Torchlight II (`<ports>/torchlight2-nx`, sondas e1–e17,
07/12/2026). Patches 33–38 de `scripts/patch_stage.py` e `src/tl2/tl2_bc_upload.h`, `src/tl2/tl2_ubo.h` desse port.

## 1. Cena 3D sem textura (só geometria iluminada)

Sintoma: menu/fase desenhados com o shader FixedFunction **sem** `_T0`; `NVN_TEXTURE_REAL` só para RGBA8/alvos;
o log tem centenas de `nvnTextureBuilderGetStorageSize` (ex.: 0x2c000, 0x56000) sem `nvnTextureInitialize` depois.

Causa: o jogo grava no arquivo da textura o `GetStorageSize`/`GetStorageAlignment` do NVN real e compara
(Torchlight: `main+0x1996168`, `+0x1997544`, `cmp x0,[x23]; b.ne`). Se diferir, desiste da textura sem erro visível.
O layout BC block-linear do Zero/ZX (`zero_bc_layout.h`) já é o do Tegra, mas o total saía arredondado a 4096;
no SDK 8.2 o block-linear alinha a **0x200** (512x512 BC1 com mips = 0x2b400, não 0x2c000).
Correção: total BC e alinhamento BC = 0x200 (patch 33). Como achar o ponto de comparação: mapear o slot NVN
(`build/dis/find_slot.sh <página> <offset>`) e ler o código em volta do `blr` do GetStorageSize.

## 2. Texturas BC no Mali-G31 estouram a RAM

O Mali-G31 do R36S **não tem S3TC/BPTC** (só ETC1/ETC2/ASTC). O T2 decodifica BC para RGBA8 cheio: 15 atlas BC3
2048² do menu = 240 MiB → `T2_MEMORY_FLOOR` no primeiro quadro. Solução barata (`tl2_bc_upload.h`, patch 34):
decodificar, reduzir pela metade (usa os mips do jogo quando existem, senão média 2x2) e subir em 16 bits
(opaco → RGB565, alfa binário → RGBA5551, alfa contínuo → RGBA4444) = ~1/8 do RGBA8, menor que o próprio BC.
Tela 640x480 com jogo feito para 720p: sem perda visível. `GL_TEXTURE_MAX_LEVEL` acompanha os níveis enviados.
Controles: `TL2_TEX_LOD` (1), `TL2_TEX_MIN` (128), `TL2_TEX_16` (1).

O piso `T2_MEMORY_FLOOR_MIB` olha só `MemAvailable` e ignora o que o zram ainda absorve: com zram ativo, 48 e 24
pararam na carga; 12 passou (o pico é a carga, depois fica ~110 MiB livres).

## 3. Lentidão: o que pesou (menu do Torchlight, 510 → 300 ms por quadro)

| Medida | Ganho | Como ver |
|---|---|---|
| Conjunto de produção do Infernax (`COTM_GL_THREAD`, caches, `COTM_COUNTER_CPU_TIME=1`); **sem** `COTM_ASYNC_FRAME` (para com `NVN_LC2_ASYNC_STAGE_PROGRAMS_UNQUALIFIED` fora do Animal Well) | 66 ms de `glFinish` por contador somem | `NVN_PROFILE_DETAIL counter-ms` |
| UBO: anel de 4 MiB com `glMapBufferRange` UNSYNCHRONIZED + não reenviar bloco igual ao anterior (só 27% são enviados) | replay 250 → 205 ms | `TL2_UBO_RING_PROFILE` |
| Espera privada por thread em ArbitrateLock e WaitProcessWideKey (o T2 faz `pthread_cond_broadcast(&kernel_changed)` ao fim de **toda** SVC e todos dormiam nela) | 380 → 349 ms | strace: futex com EAGAIN; perf no kernel |
| `SleepThread` direto no tratador do sinal (sem `kernel_mutex` nem broadcast) e sem broadcast em 0x1a/0x1b/0x1c/0x1d | 349 → 318 ms | `perf -g`: chamador `signal_dispatch` (svc 0xb) e `signal_handler` (lock) |
| `port_clocks.py` do Infernax (DDR 666, GPU 520, CPU performance, guarda térmica) | 318 → 300 ms | o R36S chega a 82–83 °C em sondas seguidas |
| Stubs de TLS com offset grande (`virtual_tpidr` a TP+0x15ee0 não cabe no LDR imediato → o T2 não instalava nenhum stub: `TLS_READ_STUBS sites=0`) | 9,4 milhões de sinais a menos; pouco efeito no menu, conta na carga | `tls_trap_reads` no `STOP` |

Stub para offset grande, mesmos 16 bytes e sem registrador extra:
`mrs rt,tpidr_el0; add rt,rt,#hi,lsl #12; ldr rt,[rt,#lo]; b volta` (patch 35).

## 4. Método de perfil no R36S (perf e strace existem no dArkOS)

- `scripts/perf_probe.sh <espera> <dur>` e `perf_g.sh` (com `-g`) do port: rodar com `nohup` no aparelho em paralelo à
  sonda (um `ssh ... &` local às vezes morre antes de gravar). `sudo -n perf report --sort pid,dso` / `dso,sym`.
- Kernel 4.4 sem `/proc/kallsyms`: `ffffff800899e7xx` no topo é o ponto após troca de contexto (dormir/acordar);
  com `-g`, o primeiro endereço do binário host na cadeia (`addr2line` no WSL) mostra quem dorme.
- `strace -f -c -p` por 10 s dá futex/nanosleep/rt_sigreturn (= SVCs por sinal); `strace_tid.sh` separa por thread.
- `/proc/pid/task/*/stat` + `THREAD_ENTER ... host_tid` ligam tid do host à thread do jogo.

## Texto/UI invisível com o carregador T2 (torchlight2-nx, 07/12/2026)
- Sintoma: arte e logo aparecem, **nenhum texto** (nem "PRESS + TO PLAY"); o jogo parece não aceitar botão.
- Causa: atlas de fonte **R8 com swizzle RRRR**; com `ZERO_ZX_GAME` o `nvn_texture_decode_upload` decodifica R8 com identidade
  (R,0,0,0 → alfa 0) porque espera o wrapper `zero_r8_*` dos shaders do Animal Well. Jogo com shaders próprios = alfa sempre 0.
- Diagnóstico de 1 sonda: `MOMO_TEXTURE_STATS=1 MOMO_TEXTURE_STATS_AFTER=<quadro>` → `format=0x1 ... a=0..0/0`.
- Correção: aplicar o swizzle real no upload (patch 39 em `ports/torchlight2-nx/scripts/patch_stage.py`).
- Antes de concluir "botão não funciona", confira `HID_SAMPLE` no log e **leia a tela**: o título do TL2 pede **+**, não A.
