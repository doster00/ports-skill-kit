# T2 NVN→GLES num Unity 2022 / SDK 19 (Ninja Gaiden: Ragebound, 16/12/2026)

Port: `<ports>/ninjagaiden` (runtime `native-pipi` do Pipistrello, GPL3 NextOS/Muse). Detalhe e evidência em
`experiments/2026-12-16-{A-guest,C-primeiro-quadro,D-injecao-primeira-fase}.md` daquele port. Resultado: título e
primeira fase por captura no RG43H Pro, ~15 q/s com diagnóstico ligado.

## Paradas em ordem e o que resolveu (cada uma escondia a seguinte)

| Sintoma no log | Causa | Correção (arquivo do host) |
|---|---|---|
| `AUDREN_DEVICE_PARAMETER`/revisão desconhecida | audren **REV15** (SDK 19) | aceitar REV13–15 com layout REV12 (`audren.h`, `audren_voice.h`) |
| aborto ao negar `hwopus` | Wwise abre o serviço Opus mesmo sem tocar Opus | serviço `hwopus` mínimo via libopus (`hwopus.h`, `ipc.h`) |
| textura alvo 5/6 rejeitada | MSAA | alvo 2D sem amostras (`nvn_textures.h`) + `nvnCommandBufferDownsample` (entrada 401) como `glBlitFramebuffer` |
| parada em slot sem textura | Unity deixa slot vazio | textura 1x1 preta (`nvn_render.h`) |
| `pc=0` em proc NVN nula | proc desconhecido devolvido como NULL | 256 stubs numerados que imprimem o nome e saem (`nvn_bridge.h`) — mostra qual implementar |
| **tela azul** com tudo "real" | NVN 19 não marca programa gráfico em `control+0x70c==0xc`; o host classificou como compute | classificar pelo SPH (`T2_SHADERS=1`); sem SPH = compute |
| `ZERO_SHADER_NOT_PINNED` a cada área nova | shader fora do catálogo | rodar com coleta (`collect 1`), importar, retraduzir (ciclo `scripts/cycle.sh`) |
| `NVN_RECEIPT_DIRECTORY` errno 0x11 | run_id aleatório repetiu diretório | aceitar EEXIST; run_id = horário |
| `CPU_FAULT` com x21=0 em laço de escrita, depois de pedido de 16/32 MiB | **alias de 4 GiB** (herdado) não cabe o VAMM do Unity | alias maior: `NG_ALIAS_GIB=32` + `BC_MEMORY_BUDGET_MIB=1792` |
| `ZERO_R8_RENDER_TARGET_CONTRACT` | contrato do Zero exige pool 0x4; Unity usa pool 0xa2 | só logar (`NG_R8_TARGET_RELAXED`), parar se half/scaled/lazy |

## Lições que valem para outros ports T2

- **Memória do Unity no T2 = alias, não heap.** Nenhum `svcSetHeapSize`; tudo vem de `MapPhysicalMemory` (svc 0x2c) no alias
  (InfoType 2/3). Subir só `BC_MEMORY_BUDGET_MIB` com alias de 4 GiB faz o jogo cair **mais cedo** (2048/1792/3285 MiB
  pioraram). Primeiro aumente o alias (Switch real tem ≥ 64 GiB; o limite útil é não encostar no heap em 0x1000000000).
- Falta de memória do alocador do Unity aparece como `CPU_FAULT` num laço que escreve a partir de um ponteiro zero logo após
  `bl` do alocador; desmonte com `aarch64-linux-gnu-objdump -D -b binary -m aarch64 --start-address=…` no `main.text.seg`.
- **Inject:** "a" = BTN_SOUTH = **B** do Switch; para "Press A" use "b". Confirme pelos bits em `HID_SAMPLE`
  (A 0x1, B 0x2, X 0x4, Y 0x8, + 0x400, esquerda 0x1000, direita 0x4000).
- Wwise de Switch pode sair por `audout:u` (não só audren): procure `AUDOUT_HOST_OPEN` antes de concluir "sem som".
- Antes de culpar o tradutor numa tela de cor sólida, confira a classificação do programa (`NG_BIND_FRAME`) e o uniform do draw.
- RomFS: `mkromfs.py` + conferência por SHA-256 de cada arquivo (`verify-romfs.py`) evita caçar defeito de dado.

## Texto TMP invisível ou embaralhado, e glFinish por lista (16/12)

- **Invisível:** Alpha8 = R8 com swizzle `0,0,0,R`; em GLES3 o host desliga o wrapper de shader (`BC_WRAPPERS_OFF`) e nada
  aplicava o swizzle. Use `GL_TEXTURE_SWIZZLE_*` nativo.
- **Embaralhado:** atlas escrito pelo jogo direto no pool (flags 0) é block-linear do Tegra; o refresh lia linear. Des-embaralhar
  só o que o host não escreveu em linear (cópia/WriteTexels). Diagnóstico: `MOMO_TEXTURE_STATS=1 MOMO_TEXTURE_THUMB=512`.
- **Lento:** ~13 `glFinish` por quadro; `MOMO_SUBMIT_FINISH=0` levou o quadro de 100 para 70 ms (GPU estrangulada a 300 MHz
  por calor; `performance` não impede). Conferir a imagem por captura ao adotar.
- Código: `<ports>/ninjagaiden/src/ng-nx/native-pipi/{nvn_textures.h,nvn_render.h}`. Vale conferir no Pipistrello.


## "Frameskip parece CPU" — medir antes (Ninja Gaiden, 16/12/2026)
- Scripts prontos em `<ports>/ninjagaiden/scripts/`: `cpusample.sh` (CPU por núcleo/thread), `perfrec.sh`
  (`perf record -g`; no perf 6.12 a chave é `--sort pid,dso,sym` e `--tid N`), `perfsched.sh` (sched_switch/wakeup → quem acorda quem).
  Cuidado: dentro de `ssh "..."` escape `\$(pgrep ...)`, senão roda no PC.
- Resultado típico T2: nenhuma thread a 100%; o teto foi a GPU cair a 300 MHz por calor. Ver clocks/temperatura em toda medida.
- Ganho barato no replay: `COTM_RESOURCE_LOOKUP_CACHE=1` (−30% CPU; a busca varria 4096 texturas por draw).
  `getenv` por draw custa ~6% (strncmp): `ng_env.h` / `NG_GETENV_ONCE` no runtime do NG.
- `COTM_ASYNC_FRAME` (replay paralelo) só é qualificado no Animal Well; nos outros para com `..._STAGE_PROGRAMS_UNQUALIFIED`.
- Teste por `run-test.sh` precisa do mesmo `T2_SETTINGS_PATH`/aspecto do launcher, senão mede outra área de saída.

## Calor, clocks fixos, dock e `use-sleep-for-yield` (Ninja Gaiden, RG43H, 16/12/2026, fase H)
Detalhe e tabelas: `<ports>/ninjagaiden/experiments/2026-12-16-H-clocks-dock-texturas.md`.
- **RG43H (RK3562) corta a GPU primeiro.** `soc-thermal` usa `power_allocator` (trip passivo 75 °C): com clocks de fábrica
  (GPU 900, CPU 2016) a GPU vai a 300 MHz no 2.º minuto e o jogo cai de 25 para 16 q/s. **CPU 1416 MHz + GPU 700 MHz
  fixos** seguram 20,3 q/s por 8 min a 75 °C (+25%); CPU 1200 + GPU 800 dá 18,6 (CPU passa a limitar o replay).
  Fixar = `scaling_max_freq` / devfreq `max_freq` com governor `performance`, restaurando na saída
  (`ports/ninjagaiden/console/run-test.sh`, variáveis `NG_CPU_KHZ`/`NG_GPU_HZ`). Ensaio: `scripts/clk.sh` + `clksum.py`.
- **`boot.config` `use-sleep-for-yield=25`** (Unity no Switch): `Job.Worker N` e `UnityGfxDeviceWorker` trocam yield por
  `svcSleepThread(25 µs)` em laço → ~7.500 acordadas/s por thread no Linux. Achar: SVC 0xb com `arg0=0x61a8` no log
  (contagem por thread) + nome em `ThreadType+0x180` (`NG_SLEEP_WHO=1`). Remédio no runtime: `NG_SLEEP_MIN_NS=1000000`
  (sono curto vira 1 ms): mesmos q/s, −2,7 °C. Vale para todo Unity Switch no T2 (Pipistrello e outros têm o mesmo valor).
- **Dock reduzido** (`pipi_dock_res.h`, mesma função do Unity 2022.3.62f3, no NG em `main.text+0xbed798/79c/7b0/7b8`):
  só troca os 4 alvos 1280x720 (o jogo já usa vários 960x540): +3% (20,9 vs 20,3). Pouco ganho; não adotado.
- **Texturas:** sprites são ASTC 4x4 (0x79) enviados comprimidos à Mali (1 B/px); meia resolução + 16 bits do
  `tl2_bc_upload.h` só serve a BC→RGBA8 (aqui ~12 texturas pequenas). O volume está em RGBA8 0x25 com flag
  `COMPRESSIBLE` (945 criações, 361 MiB acumulados), provavelmente alvos de render: reduzir exige saber quais nunca são
  alvo antes de mexer.
