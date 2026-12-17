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

## Battle Chasers no RG43H Pro (13/12/2026)

- No ELF `018552f9`, o launcher com `BC_GL_CONTEXT bc_gles3=0` parou antes do primeiro draw com `ZERO_R8_SHADER_WRAPPER`. Com `BC_GLES3=1`, o mesmo ELF no mesmo launcher criou o primeiro draw e apresentou quadros. A versão de GLES reportada pelo driver (`OpenGL ES 3.2`) foi igual nos dois casos. O valor `bc_gles3` do runtime identifica o caminho usado.
- As capturas KMS mostram se o painel saiu do console de texto. Use o FFmpeg do dArkOS para gravar `bgr0` cru e `tools/device/raw2png.py <arquivo> 1024x768 bgrx` no PC. O FFmpeg do RG43H não tem encoder PNG. Sonda com timeout e restauração do ES em `<ports>/battlechasers/scripts/rg43h-probe.sh`.
- Nesta build, o modo `T2_READBACK_OFF=2` ainda gastava 78–115 ms por quadro em readback antes da primeira imagem. O modo `1` retirou esse custo dos quadros amostrados, mas o painel continuou preto. Use a captura KMS para confirmar a imagem antes de comparar desempenho entre os modos.

## Material PBR do Unity espelhado/listrado: probe BC6H e LUT R16 (Pipistrello, RG43H, 14/12/2026)

Sintoma: objeto 3D com o Standard do Unity (BRDF3, espaço gama) parece cromo: reflexo nítido em material áspero e
faixas brancas de especular. O tradutor estava certo (LOD = `r·(1,7−0,7r)·6`); o erro estava em duas texturas do host.
1. **Reflection probe BC6H** (formato NVN 0x50, cube 1024², 11 níveis) virava **RGBA32F**. No GLES 3.0 o float32 só
   filtra com `GL_OES_texture_float_linear` (ausente no Mali-G52) e o host rebaixava para `NEAREST` sem mip
   (`PIPI_FLOAT_LINEAR_NEAREST` no log) → `textureLod` sempre no nível 0. Correção: guardar como **RGB9_E5**
   (`glTexImage2D(face, lvl, GL_RGB9_E5, …, GL_RGB, GL_UNSIGNED_INT_5_9_9_9_REV)`), HDR e filtrável no ES3 core,
   4 B/px em vez de 16 (cube 1024² cai de ~134 MB para ~34 MB de GPU). RGBA16F também filtra no ES3 core (8 B/px).
2. **R16_UNORM** (formato 6, LUT `NHxRoughness` 256x64) era expandido para RGBA8 com o **byte baixo em R**: o `.r`
   amostrado era ruído, multiplicado por 16 no especular. Correção: R = `(v·255+32767)/65535`.
Como achar: força `pbrdbg` no `gen_catalog.py` do Pipistrello (faixas horizontais com albedo; metálico/suavidade/LOD;
cube no LOD calculado; cube no LOD 0; alfa) e `grep -E "PIPI_FLOAT_LINEAR|R16_SAMPLING|ZERO_CUBE_REAL"` no log.
Código: `ports/pipistrello/muse-handoff/pipistrello/build/native-pipi/{nvn_textures.h,nvn_render.h,nvn_texture_formats.h}`
(originais `*.before-e5`, `*.before-r16`). Vale para qualquer host T2 com Unity PBR (Battle Chasers usa o mesmo host).

### Continuação: a causa principal era a tabela de formatos de VÉRTICE (Pipistrello, 14/12/2026)

As duas correções acima não bastaram: o console seguia com laterais pretas/listradas. Três medições separaram as partes:
1. **Textura**: ASTC 4x4 (NVN 0x79, 2048²) gravado por `PIPI_ASTC_DUMP=1` e decodificado no PC
   (`texture2ddecoder.decode_astc(dados, w, h, 4, 4)`) saiu íntegro → tiling Tegra e upload certos.
   Cuidado: o primeiro upload vem zerado (antes do guest escrever); pule dumps só com zeros.
2. **UV**: força `pbruv` no `gen_catalog.py` (metade esquerda = albedo puro, direita = `fract(uv)` e azul se UV fora
   de [0,1]) mostrou UV fora do atlas e saltos entre triângulos.
3. **Causa**: `nvn_vertex_format.h` tinha entradas acrescentadas com o enum deslocado: `0x11` (**RG16F**) lido como
   RG8_SNORM, `0x29` (**RGBA16F**) como RGBA8_SNORM, e `0x0e/0x1a/0x1b/0x08/0x09` também errados. Malha do Unity com
   compressão de vértice usa exatamente RG16F (UV) e RGBA16F (normal/tangente). Enum oficial NVNformat: R8=1, R8SN, R8UI,
   R8I, R16F=5, R16=6, R16SN, R16UI, R16I, R32F=0xa, R32UI, R32I, RG8=0xd, RG8SN, RG8UI, RG8I, RG16F=0x11, RG16=0x12,
   RG16SN, RG16UI, RG16I, RG32F=0x16, RG32UI, RG32I, RGB8=0x19, RGB8SN, RGB8UI, RGB8I, RGB16F=0x1d, RGB16, RGB16SN,
   RGB16UI, RGB16I, RGB32F=0x22, RGB32UI, RGB32I, RGBA8=0x25, RGBA8SN, RGBA8UI, RGBA8I, RGBA16F=0x29, RGBA16,
   RGBA16SN, RGBA16UI, RGBA16I, RGBA32F=0x2e. Half no GLES3 = `GL_HALF_FLOAT` (0x140B), não normalizado.
Depois da correção o console 3D ficou igual à textura original (azul, botões cinza, logo) e um sprite que saía como
silhueta azul (Pippit na cena do táxi) voltou à cor. A tabela original da NextOS só tem entradas certas (as erradas
eram nossas); ao acrescentar formato, siga o enum acima e registre `PIPI_VERTEX_FORMAT_SEEN`.
Regra: **objeto 3D com textura "listrada" → teste UV antes de material**; uma força de UV custa um teste.


## Graveyard Keeper (Unity 2018 IL2CPP) no RG43H: replay, entrada, resolução e memória (15/12/2026)

Pasta: `<ports>/graveyard-keeper/experiments/switch-t2` (ESTADO.md "Fase 1b"). Vale para outros jogos no carregador T2.
- **Antes de otimizar, desligue o diagnóstico**: o `run-test.sh` herdado liga `BC_DIAG=1 BC_SHADER_DUMP=1`.
- **Buscas lineares no replay**: `nvn_render_resources` varre 4096 texturas a cada draw sem `COTM_RESOURCE_LOOKUP_CACHE=1`
  (e a tabela de dicas de 256 colide: subir para 4096); `nvn_program_resolve_key2`/`nvn_program_find` varrem 1024
  programas — dica por hash revalidada. GK: replay CPU 49 → 22 ms/quadro, período ~100 → ~70 ms.
- **Perfil por thread**: `perf record -p <pid>` + `perf report --sort pid` e `--tid`; pid certo = o do exe (`readlink
  /proc/<pid>/exe`), não o wrapper (`console/perfgk.sh` do GK). Some os núcleos: se nenhuma thread satura, o tempo
  está em esperas em série (glFinish, sincronia entre threads), não em CPU.
- **Fila assíncrona + `COTM_EARLY_FENCE=1`** resolve o "reuso do anel de comandos antes de concluir" do Unity 2018
  (a fence do jogo é sinalizada ao fim do replay na CPU), mas o tempo de GPU só migra do glFinish para o swap.
- **Injeção de botões**: o `inject.py` "a" = BTN_SOUTH = **B** do Switch (HID 0x2). Telas "aperte qualquer botão"
  aceitam, menus não (B = voltar). Use "b" (BTN_EAST) para o A do jogo. Confira `HID_SAMPLE buttons=`.
- **Tela preta com só uma caixa de texto** pode ser a tela "Press A" (quad preto opaco de tela cheia): aperte A antes de
  caçar draw vazio. Censo por draw: `MOMO_FBO_FRAME=N MOMO_FBO_FRAMES=1` (nonblack por draw) + `MOMO_ATTR_PAIR=v/f`
  + `MOMO_TEXTURE_STATS=1` (conteúdo/swizzle da textura amostrada).
- **Modo dock com resolução reduzida não serve para jogo com zoom inteiro mínimo**: a 640x360/960x540 a UI sai cortada
  (só 720 de altura enquadra) e o custo quase não muda quando o gargalo é CPU. Medir antes: período 88/88/93 ms.
  Constantes 1920x1080 a trocar, se precisar: render do Unity, janela NVN (backbuffer), depth do backbuffer (via shim
  `nvnTextureBuilderSetSize2D`) e padrões do C# (`pipi_dock_res.h` do GK).
- **Memória**: `BC_MEMORY_BUDGET_MIB` (padrão 1536) é o total que o guest vê; abaixo do necessário o malloc do jogo
  aborta (AbortObserver + SIGILL). Acima da RAM, o zram do kernel absorve até travar em thrashing. Meça com smaps
  (anon/swap) + `/sys/kernel/debug/mali0/gpu_memory` (páginas da GPU) — `console/memgk.sh` do GK.
