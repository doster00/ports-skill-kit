# Jogo de Switch com OpenGL da NVIDIA sobre o runtime NextOS: o que adaptar

Medido no Aggelos (Clickteam, 02/12/2026, RG43H/Mali-G52 g29p1). Projeto: `<ports>/aggelos` (STATUS.md).

## Método

- SDK 22 pode usar ZBIC nos segmentos de NSO (flag 7). `tools/switch/swpkg.py` lê esse formato com o pacote Python opcional `zbic`; confirme os hashes de cada segmento. Validado no `main` do Well Dweller (`welldweller/STATUS.md`).
- Reaproveitar a árvore `20XX_ArkOS/work/native` do adaptador 20XX (GPL3) **sem editar**; cada mudança é uma substituição de texto
  com contagem esperada num `build.py` próprio. Gerar `image_table.h`/contrato/`xx_entries.h` a partir dos símbolos do NSO
  (o `xx_gles.h` procura o GL em `subsdk1` e o nnSdk em `subsdk0`: no Aggelos são `subsdk0` e `sdk`).
- Ciclo de teste: compilar no WSL (Zig, `-mcpu=cortex_a53` para servir RK3562 e RK3326), `scp` do binário, rodar com tempo limite,
  captura kmsgrab, injeção de botões por evdev. Cada parada do runtime (`STOP status=…`) diz o que falta.

## Armadilhas encontradas (valem para outros títulos)
| Sintoma | Causa | Correção |
|---|---|---|
| `STOP UNIMPLEMENTED_IPC_COMMAND` | serviço/comando que o 20XX não usava | despacho próprio antes do stop; log de endpoint+comando para identificar (ex.: `ICommonStateGetter` 60/61) |
| salto para `pc=0` depois de chamada GL | GLEW do jogo só carrega funções da versão/extensões anunciadas; o jogo chama GL 4.x sem checar | anunciar GL 4.5 + ARB cobertas pelo GLES 3.2; preencher ponteiros `__glew*` com trampolins que resolvem no 1.º uso |
| preenchimento some antes do jogo usar | **o rtld zera a .bss dos módulos (memset do rtld pelo MOD0) depois do loader** | preencher no 1.º `eglGetProcAddress` |
| RSS enorme logo no boot (500 MB) | mesmo memset do rtld tocando a .bss inteira | incluir o memset do rtld no trap de zero preguiçoso e permitir `main.data.seg` no escopo (`madvise`) |
| shader não compila | GLSL desktop 450/150 com comparação float×int | `#version 300 es` + precisões; se falhar, inteiros das comparações → float |
| imagem de cabeça para baixo | `glClipControl(GL_UPPER_LEFT)` | `glClipControlEXT` (Mali G52 tem) + V invertido no quad de apresentação |
| ~9 fps com CPU ociosa | `SendVibrationValue(0)` várias vezes por quadro, cada uma esperando a thread do SDL | não reenviar valor igual |
| custo por draw cresce no quadro (Mali) | laço de lista do driver por render pass a cada draw (quadrático) | `glFlush` a cada 16 draws: draws 10,8 → 5,2 ms/quadro |
| conteúdo menor que a tela | runtime Clickteam do Switch assume 1280x720 | informar 1280x720 e deixar o blit reduzir |
| jogo fecha na troca de sala/cena (`STOP AUDREN_STOP_PENDING_WAVES_REQUIRED`) | voz parada com wave buffers na fila; o runtime só descarta a fila com `ANIMAL_WELL_SHADERS` | descartar a fila no `#else` (como o servidor do Switch); ver `build.py` do Aggelos |

| título estático, HID registra os botões, apenas a thread principal gira lendo o buffer de toque | Well Dweller, SDK `fed212d6…`: o leitor em `sdk+0x506ca8` rejeita versão ímpar, mas o produtor usava o número da amostra como versão | publique versão ímpar durante a escrita e par ao terminar, com barreiras de memória. Mantenha o número da amostra consecutivo. RG43H confirmado até a introdução de jogo novo (04/12/2026, `welldweller/STATUS.md`). |

### GameMaker YYC (Crypt Custodian, 02/12/2026: título no RG43H na 1.ª sessão)
O runner usa o caminho GLES: o `opengl` só exporta `egl*` e todo `gl*` vem do `eglGetProcAddress` (sem GLEW, sem GL 4.5 falso).
Função ausente no host → devolver **NULL** (o GameMaker confere). Fontes: `ports/crypt-custodian/src/{tools/build.py,cc/}`.

| Sintoma | Causa | Correção |
|---|---|---|
| `STOP UNSUPPORTED_LAUNCH_PARAMETER_KIND detail=1` | `PopLaunchParameter(kind=1)` (canal do usuário) | responder **0x480** (`NoDataInChannel`); 0x680 faz o SDK abortar |
| `malloc(): invalid size (unsorted)` no host | **bug do normalizador de shaders do 20XX**: move `#extension` para o topo sem contar no `malloc` | buffer `ver_len + 2*pos + …` (o SIGABRT com `backtrace()` + `addr2line` achou `shim_glShaderSource`) |
| `STOP INVALID_ROMFS_READ_RANGE` (~320 MB) | `audiogroup1.dat` lido de uma vez | limite de leitura 64 MiB → 1 GiB |
| `STOP AUDOUT_PCM_RANGE` | `AudioOutBuffer.next` e `data_offset` com lixo (o servidor ignora) | zerar os dois antes da checagem |
| `CPU_FAULT` no `sdk` logo após `GetGraphicsMemoryInfo`/`DumpGraphicsMemoryInfo` | `nv::` consulta o driver NVIDIA inexistente; `Dump` é `b` de 4 bytes + 12 de preenchimento | ganchos: `Get…` → memset 64 bytes (como o SDK sem gráfico); `Dump` → nada |
| `GET_SERVICE irs` / `INVALID_SESSION_HANDLE` | câmera IR: 304 precisa devolver handle de memória compartilhada | endpoint próprio: `shared_create(0x8000, leitura)`, 311 devolve handle, resto sucesso |
| outros | `set` 9 (`GetKeyCodeMap2`), `hid` 128 | buffer zerado; comandos `hid` sem saída = sucesso |
| **fps baixo (13 no título, 11 em jogo) com CPU sobrando** | `SendVibrationValue(0)` várias vezes por quadro; cada um espera uma volta da thread SDL (`hid_rumble_request`, 95% do bloqueio da principal no `perf record -e sched:sched_switch -g`) | valor igual ao último aplicado responde na hora (`input_host.h`): **11 → 28,5 fps**. Vale para qualquer jogo Switch que mande vibração por quadro (o Animal Well tinha `AW_RUMBLE_OFF`) |
| estalo, `underrun` ~4% constante | audout com só 2 buffers de 800 amostras (33 ms); o buffer só voltava ao jogo depois de tocado | devolver o buffer quando ele já foi copiado para o anel do host, até 3200 amostras adiantadas (`audout_queue.h`): underrun 0 |

Diagnóstico de ritmo que funcionou: `/proc/<pid>/task/<tid>/schedstat` duas vezes com 5 s de intervalo dá rodando / fila /
(resto) dormindo por thread. Isso separa "falta CPU" de "espera". Depois, `perf record -e sched:sched_switch -g -t <tid>`
filtrado por `prev_state=S` mostra onde a thread dorme. **Cuidado: isso conta eventos, não tempo.** No Crypt Custodian,
depois da vibração, metade dos *eventos* de sono estava no mutex global do runtime, mas medindo o tempo (`CC_SVC_STATS`
no build.py do port) a principal esperava esse mutex só 0,4%. O tempo estava no `eglSwapBuffers` do Mali:

| Sintoma | Causa | Correção |
|---|---|---|
| fps preso (~29) sem falta de CPU; `XX_PROF=1` mostra `swap` alto (13 ms/quadro) | o swap (SDL kmsdrm + Mali gbm) espera a GPU acabar o quadro: CPU e GPU em série. Não é vsync: o fps muda de forma contínua com a resolução | renderizar no tamanho do painel, mantendo `AGG_DISPLAY_*` em 1280x720: **29 → 37,5 fps** na fase, título 60. No Crypt Custodian o cálculo é automático (`cc_render_from_panel` no build.py: maior 16:9 que cabe, até 1280x720, `XX_RENDER_SCALE` opcional); copiar para outros ports do 20XX em vez de fixar `XX_RENDER_W/H` no lançador |
| mesmo sintoma, GPU só ~50% ocupada (`/sys/class/devfreq/ff320000.gpu/load`); a principal dorme em `futex` dentro do libmali enquanto `mali-cmar-backend` fica em `ppoll` | o `eglSwapBuffers` do libmali espera **todo** o trabalho enviado pelo contexto, não só o da janela. Por isso adiar o swap na mesma thread (swap N-1 no início do swap N) não muda nada, e GPU em `performance` também não | **apresentar em thread própria**: contexto do jogo sem superfície (`EGL_KHR_surfaceless_context`), FBO do jogo com 2 texturas de cor alternadas, `glFenceSync` + `glFlush` no swap; contexto compartilhado na outra thread faz `glWaitSync` + blit + `SDL_GL_SwapWindow` (entrar por `SDL_GL_MakeCurrent`, senão o SDL2 recusa a janela). Crypt Custodian: **37,4 → 56 fps** na fase (`src/cc/cc_present.h` + 3 âncoras no build.py). Aplicado também no Aggelos (`src/agg/agg_present.h`, 4 âncoras): o fps não mudou porque o jogo se limita a 30 fps pelo próprio sono, mas a CPU da principal caiu 6,5 → 0,9 ms/quadro no swap/blit; só rende fps onde a CPU é o gargalo. Ao medir, use as mesmas variáveis do lançador (`AGG_FLUSH_EVERY=16`), senão a base sai falsamente a 20 fps |
| **mesmo sintoma em APK Unity (dtr-loader), sem fonte** | swap de 32 ms num quadro de 96 ms (Death's Door, RG43H) | a thread pode ser feita **só por LD_PRELOAD** (`deathsdoor/experiments/adapter/dtr-adapter.c`, `pt_init`/`pt_post`/`pt_main`): interpor `SDL_GL_SwapWindow`, `SDL_GL_MakeCurrent` e `glBindFramebuffer` (fb 0 → FBO próprio); funções GL por `SDL_GL_GetProcAddress` (`dlsym(RTLD_NEXT)` dá NULL porque o SDL abre o libGLESv2 por dlopen) e EGL por `dlopen("libEGL.so.1", RTLD_NOLOAD)`. Imagem certa, swap 32 → 0,5 ms, **mas fps 10,4 → ~11**: o tempo só mudou de lugar. **Antes de implementar, meça se o swap é a única espera** (sonda `DTR_SWAP_PROF`: tempo no swap e entre swaps; depois `perf sched_switch` da thread de render). Se o resto do quadro já for espera ou CPU do driver, a thread não rende. No Death's Door, `perf sched_switch -a` (com `-p` a volta da thread não é gravada e o tempo some) mostrou a UnityGfx dormindo 43 % em `sem_wait` do libmali com e sem a thread, mutex do driver ~0, e o swap da apresentadora esperando ~80 ms/quadro: a GPU é o limite (independente da resolução), apesar do `load` do devfreq em 26–55 %. Script: `deathsdoor/scripts/ddsched.sh` + `offcpu.py` |

Ferramentas: `XX_PROF=1` (ms/quadro e swap a cada segundo); carga da GPU em `/sys/class/devfreq/ff320000.gpu/load`;
perf off-CPU com `--call-graph dwarf,8192 -p $(pidof …)` (o `pgrep -f` pegou o processo errado e `-t` não gerou amostras).
O broadcast global em cada SVC (`kernel_changed`) acorda todos os waiters (milhares/s); tirar o broadcast da SVC 0xb
reduziu os despertares, mas não mudou o fps.

gdb no console não serve com esse runtime (ele usa `brk`/SIGTRAP; repassar o sinal mata o processo).

## Diagnóstico útil
- `perf record -t <pid>` na thread principal: os `.seg` de código são mapeados do arquivo, então o perf mostra `main.text.seg+off`.
- Contagem de esperas da thread principal (`SleepThread`/`WaitSynchronization`) separa "jogo dormindo de propósito" de "falta de CPU".

## Caber em ~900 MB (R36S) — Crypt Custodian, 02/12/2026
- **Leituras grandes do RomFS viram RAM anônima** (GameMaker lê `audiogroup*.dat`/dados inteiros num `pread`). Alinhe em 4 KiB os
  arquivos grandes ao montar o RomFS e mapeie o arquivo (`mmap MAP_PRIVATE|MAP_FIXED`) sobre o miolo alinhado do buffer: páginas
  limpas e recuperáveis. Crypt Custodian: ~490 MB deixaram de ser anônimos (patch `CC_ROMFS_MMAP` em `ports/crypt-custodian/src/tools/build.py`).
  Sem o alinhamento no RomFS, o destino alinhado não basta (offsets …1d0).
- **Textura da GPU não aparece no VmRSS**: olhe MemAvailable. Com render a 640x360, reduzir 2x as páginas ≥ 1024² na subida
  (`CC_TEX_HALF`, inclusive o `glTexSubImage2D` nelas) não custa nitidez visível e liberou ~380 MB.
- **Pico de RAM transitório dentro do Mali com poucos objetos GL** (Aggelos no R36S, 02/12): atualizar com `glTexSubImage2D` um atlas
  grande ainda usado por draws pendentes faz o driver copiar a textura inteira (copy-on-write); dezenas por quadro = centenas de MB e OOM.
  Meça com `sudo cat /sys/kernel/debug/mali0/gpu_memory` (páginas de 4 KiB) × soma dos objetos GL. Correção: `glFinish` antes do
  `TexSubImage` em textura grande se houve draw desde a última sincronização (`AGG_TEXSUB_SYNC`, `ports/aggelos/src/agg/aggelos_glmem.h`): 400 → ~95 MB.
- Captura por `glReadPixels` (`XX_CAPTURE`) pode omitir as faixas do letterbox; confirme a proporção na tela.

## Desempenho no A53: perf -g e pular o Draw (Crypt Custodian, 02/12/2026)
- O código do guest (NSO) mantém frame pointer: `perf record -g` desenrola até `_start`; agregue o tempo inclusivo por endereço de retorno com `perf script -F ip` para achar Step × Draw sem símbolos.
- GameMaker 2024.4 anda 1 passo por quadro: pular o desenho da sala em quadros alternados (desviar o `bl` por um trampolim numa página própria a menos de 128 MB; a folga do fim do `.text` é usada pelos stubs de TLS) levou o R36S de ~33 para ~47 passos/s. Detalhes: `<ports>/crypt-custodian/experiments/2026-12-02-r36s-drawskip.md`.

## Patch de desempenho no código do guest (prfm em laço de lista ligada) — Aggelos, 02/12/2026

- Lugar para trampolim: a **sobra zerada da última página do `.text`** do NSO (entre `file_size` e `map_size`), ao alcance de `b`.
  Os stubs de TLS do runtime usam o **começo** dessa sobra e são instalados antes dos ganchos: use o **fim** e confira que está zerada.
  Instale depois de `xx_install_hooks` (mprotect RW → escreve → `__builtin___clear_cache` → RX), conferindo os opcodes originais.
- Use só registradores comprovadamente mortos em todos os caminhos depois do ponto (leia os destinos dos desvios); `ldr` de registrador
  escalado só aceita `lsl #3` para 64 bits (objeto de 16 B: `lsl` separado).
- Em laço de cadeia (`próximo = lista[obj+N]`) no A53 em ordem: o ganho vem de **sobrepor** as faltas (as linhas do próximo objeto
  em voo enquanto o atual é testado); r17 não cai (prefetch conta como refill). Aggelos: −12% de trabalho por quadro.
- **Medição:** jogo que dorme para cravar o ritmo quantiza o fps (Aggelos: múltiplos de 16,7 ms → 20,0 fixo); e o layout da memória
  pode mudar entre execuções (mesma sala: 49 ou 57 ms/quadro). Compare **trabalho por quadro** ((tempo − sono)/quadros, com
  `AGG_WAIT_STATS`) e ciclos/quadro no **mesmo layout**, com repetição; fps sozinho engana. Detalhes: `<ports>/aggelos/experiments/2026-12-02-floresta-objetos.md`.

- Preserve a resolução lógica de 1280×720 no Well Dweller. Informar 640×480 ao jogo no R36S disparou IPC 0x7e5; a resolução lógica original permitiu renderizar em 640×360 no painel 640×480 e chegar à seleção de idioma (04/12/2026, `welldweller/STATUS.md`).
- **FPS baixo com amostras no leitor Npad do SDK:** confira se ele repete a leitura ao encontrar uma versão ímpar (Well Dweller v196608, `sdk+0x4fcec4`). Publique versão ímpar antes de escrever e par ao concluir. Mantenha o número consecutivo da amostra no payload e publique o tail após a escrita. No R36S, o laço caiu de 181/1.400 para 0/1.113 amostras da thread principal. Confirme o protocolo no SDK de cada jogo. [Experimento do Well Dweller](../../../ports/welldweller/experiments/2026-12-04-r36s-fps.md).
- **Baixar a resolução de verdade = modo dock** (Absolum 08/12/2026; Aggelos em teste): no modo portátil muitos jogos fixam 1280x720 e ignoram
  `GetDefaultDisplayResolution`; no dock eles a leem. No runtime NextOS do Aggelos: `AGG_OPMODE=1` (ICommonStateGetter 5/6 = dock/Boost)
  + `AGG_DISPLAY_W/H` + `XX_RENDER_W/H`, e `XX_RT_NOSCALE=1` se o jogo já desenhar na resolução informada (senão o shim reduz de novo).
  Confira no log se o jogo chama o comando 5 (`AGG_OPMODE command=5`). No DroidPlay o equivalente é `DM_OPMODE=1` + `DM_DISPLAY_W/H`.
