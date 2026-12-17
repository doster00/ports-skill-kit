# Unity de PC pelo pmunity: armadilhas e correções já comprovadas

Escopo: pmunity (wild1walker/portmaster-unity) rota android armv7 Mono, jogos GOG/Steam, RK3562 e RK3326, nov/2026.
Fonte: ports `moonlighter`, `undermine`, `haiku`, `childrenofmorta-gog`, `graveyard-keeper`, `monster-sanctuary`,
`skul-linux`, `enterthegungeon` (cada um tem ESTADO/AGENTS com os detalhes).

## Montagem
- `unzip` pulou subpastas do instalador GOG → extraia com Python (zipfile). Inno: `innoextract`.
- Clone do pmunity em `D:` tem CRLF e parece "tudo modificado" no WSL: use o clone do WSL `~/gk/portmaster-unity`.
- `pmu` precisa de `PMU_TPK=<venv>/site-packages/UnityPy/resources/lzma.tpk`, senão nenhum bundle abre.
- Doador falha com `~/.android/debug.keystore` criado por JDK novo: renomeie, o Gradle gera outro.
- Desde nov/2026 `python -m pmunity` não existe: use o `pmu` host `~/gk/target-pmu-host/release/pmu` com
  `PMUNITY_REPO=~/gk/portmaster-unity` (o `tools/port/out/pmu/pmu` é o aarch64 do console). Modelo: `raiderkid/scripts/package.sh`.
- Doador Unity 6 no Windows: `tools/donor/Assets` upstream sem mudança e sem manifest próprio funcionou (6000.0.67f1, ~10 min;
  `raiderkid/donors/receita/LEIA.md`).
- `innoextract` com "zlib error: iostream error" no meio (e `-t` falha igual): o `-1.bin` ainda estava sendo baixado
  (`certutil -hashfile` diz "arquivo em uso"). Espere o download terminar; não é bug do innoextract 1.9 (Battle Chasers, 06/12/2026).
- Caminho com parênteses (instaladores GOG) quebra `wsl.exe -- cmd` inline: use script `.sh` com `cd "..."` e `setup_*.exe`.
- Faixas de versão do pmunity 0962e170 (dez/2026): conversor só **5.6–6000.6**; players arm64 (mono-arm64, il2cpp-arm64) só
  **2017.4+**; Unity ≤2017.3 com Mono 2.6 (.NET 3.5) não tem rota arm64; a rota android armv7 **saiu do upstream** (tag
  `last-armhf`). Unity < 5.6 só Windows = sem rota (Battle Chasers 5.5.3p1, `ports/battlechasers/experiments/port-check-gog-pc.txt`).
- CDN do Unity: em 12/12/2026 o GET integral dos instaladores 2022.3.0f1 ficou em 0 bytes; faixas de 16 MiB retornaram HTTP 206. O script `<ports>/bo-teal-lotus/scripts/download-unity.py` verifica Content-Range e tamanho por faixa. `scripts/build-donor.ps1` valida a assinatura Authenticode antes de instalar.
- Unity 2022.3.0f1, Gradle 7.2 / AGP 7.1.2: D8 deu NPE com `android-36/android.jar`; a checagem interna do editor também recusou SDK com build-tools só 30.0.2. O projeto Gradle exportado pela própria Unity compilou com compile/target API 30, build-tools 36, AAPT2 oficial 7.1.2-7984345 e exclusão das tarefas de lint do doador local. Script e logs em `<ports>/bo-teal-lotus/scripts/finish-donor.ps1` e `experiments/` do port.
- Executar `pmu` baixado de release de terceiro foi barrado pelo sistema de permissões: compile local.
- Rota armv7 (APK só `armeabi-v7a` ou Mono armv7) sem mexer no clone principal: `git worktree add --detach ~/gk/pmu-armhf last-armhf`,
  `cargo build --release -p pmu` com `CARGO_TARGET_DIR=~/gk/target-pmu-lastarmhf` (~3 min) e `PMUNITY_REPO=~/gk/pmu-armhf`
  (sem ele: "no portmaster-unity checkout"). Nessa tag não há mais `python -m pmunity`. Scripts prontos:
  `<ports>/appleknight2/scripts/{pmu-build,pmu-check,pmu-regen}.sh` (Apple Knight 2, 08/12/2026).

## Na tela / no jogo
| Sintoma | Causa | Correção |
|---|---|---|
| HUD cortada / imagem fora | jogo grava 1920x1080 nas prefs/options na 1ª vez | gravar prefs/`options.ini` com o tamanho do painel num gancho `post_install` (Moonlighter, Graveyard Keeper) |
| Trava no carregamento | Steam/GOG ausente (`SteamUtils.GetServerRealTime`, plataforma fixa GOG → DllNotFound todo quadro) | patch Cecil: checar/neutralizar a chamada ou trocar a plataforma para "sem loja" (`umpatch.py`, `compatch`) |
| Título preto até apertar Start (URP 2D) | câmera sem HDR desenha num FBO sem cor | `Camera.allowHDR = true` (`skul-linux`, `UA_GL_TRACE` mostrou) |
| Metade espelhada/transparente | inversão D3D (`UNITY_UV_STARTS_AT_TOP`) em shader que lê a cópia da tela; pmu só corrige no URP | trocar as linhas no GLES3 convertido (`haiku/grabfix`) |
| Chão magenta | `StructuredBuffer` em pixel shader D3D11 não convertido | patch pmunity SSBO GLES 3.10 + `UA_SDK_INT=22` (`childrenofmorta-gog/pmunity-ssbo-frag.patch`) |
| Sem som (FMOD) | player FMOD do pmunity só lê banks 1.10 | libs FMOD Android armeabi-v7a da versão do jogo em `lib/` via `post_install` (não redistribuir) |
| Start abre e fecha a pausa | ua_host manda Start = botão 10 + Return | trocar `UA_PAD_NAME`; `UA_KEYMAP=start:escape` pôs o jogo em teclado+mouse (revertido) |
| Dodge/LB não funciona com 2 analógicos | launcher força d-pad=analógico | zerar `UA_DPAD_STICK/UA_DPAD_SWAP` quando `ANALOG_STICKS>=2` ou RG52 |
| Carregamento muito lento | reflexão por componente (Children of Morta RMCCache: 64 s) | cache estático por patch Cecil (64→22 s); `UA_GC_HEAP=256MB` |
| GPU no limite | resolução alta | `UA_RENDER_SIZE` (960x540 no RG52) e opções baixas do jogo; conferir corte no painel |
| `UA_RENDER_SIZE` quase sem efeito; log `Hardware resolution scaling not supported, falling back to software scaling (blit)` | a opção de resolução do jogo gravou `Screenmanager Resolution` nas PlayerPrefs e a Unity desenha nela | apagar as chaves; neutralizar os botões de resolução por Cecil (Infinitevania: o jogador escolheu 4K e a tela ficou gigante) |
| imagem pequena no canto inferior esquerdo ao trocar de console (Tails of Iron, R36S→RG43H) | o save de configurações do próprio jogo guardou a resolução do outro aparelho (640x480) e a Unity desenha nela dentro da janela maior | o launcher reescreve a resolução com `DISPLAY_WIDTH/HEIGHT` antes de abrir; script em `ports/tailsofiron/launcher-patch.py` (bloco "Resolução gravada") |
| analógico só anda para um lado num console e funciona em outro (Tails of Iron: R36S ok, RG43H só esquerda) | stub nativo armv7 escalando o eixo evdev com `long` de 32 bits: `(v-min)*65535` estoura com faixa ±32767 (RG43H), não com ±1800 (R36S) | contas de eixo em `long long`; registrar o estado entregue (`TI_XINPUT_LOG` em `ports/tailsofiron/xinputstub/xinputstub.c`) |
| Cursor na tela e "controle não identificado" com `UA_POINTER=1` | modo ponteiro toma lstick/d-pad/A/B | `UA_POINTER_MOVE=none UA_POINTER_BUTTONS=none UA_POINTER_CURSOR=0` (mantém `Mouse.current` não nulo) |
| APK de celular parado em tela de toque (slider/OK; pad chega ao Unity mas a UI ignora) | UI só de toque | `UA_POINTER=1`; para não roubar A/B do jogo: `UA_POINTER_MOVE=rstick UA_POINTER_BUTTONS=l2:left`; testar com `UA_INPUT_SCRIPT="28:ptr=0.25/0.488 30:a~5 31:ptr=0.45/0.488 ..."` (Apple Knight 2, 08/12/2026) |
| Setup para em "packing the game for the player" com `pmu: error: read_str out of bounds` (ou `read_num`); `port check` avisa "globalgamemanagers: not read (no class database…)" | Unity de patch mais novo que o banco de classes do UnityPy (`lzma.tpk`, embutido no pmu): o PlayerSettings sem type tree mudou de layout. Okko 6000.3.26f1: o tpk só tem 6000.3 até 6000.3.11f1 e o objeto tem 3 ints, 1 string e 1 int a mais que a árvore do 6000.3.0f1 | Achar o objeto: UnityPy `read_typetree` por objeto do `globalgamemanagers`; achar os campos: percorrer com árvores vizinhas mostrando posição/valor (`ports/okko/scripts/ps-walk.py`, `ps-insert.py`); gerar tpk com a entrada nova (`ports/okko/scripts/tpk_ps6000326.py`, sem compressão) e exportar `PMU_TPK` num gancho `pre_convert` (o pmu prefere `$PMU_TPK` ao embutido). Reproduzir no PC com o pmu nativo leva segundos (15/12/2026) |
| Unity 6000.5+ (APK) sem som: `FMOD failed to initialize the output device (60)`, nenhuma linha OpenSL | HAL novo `PlatformAudio::AAudioPlugin`: saída por AAudio (`dlopen libaaudio.so`), negado no `so_loader.c` (`g_denied_prefix`) | falta shim `libaaudio` no runtime (callback → SDL audio); conferir com strings `fmod_output_aaudio`/`AAudioPlugin` no libunity (Apple Knight 2) |
| Unity 2021 IL2CPP (APK) no **dtr-loader** sem som: `FMOD failed to initialize the output device ... (19) Error loading file` | FMOD embutido no libunity faz `dlopen("libOpenSLES.so")` e o loader devolve handle sem `slCreateEngine` (ver com `DTR_VERBOSE=1`: `dlsym(slCreateEngine) -> NULL`); forçar `low_latency=false` NÃO muda a saída | fornecer OpenSL ES→SDL: `ports/graveyard-keeper/portmaster-unity/runtime/android/opensles.c` (pmunity, MIT) (Stranger Things 1984, 15/12/2026) |
| Parado em "Pressione qualquer botão" | ações do PlayerInput com bindings só de `<DualShockGamepad>`/`<XInputController>`/`<SwitchProControllerHID>`; o pad do ua_host é Gamepad genérico (só vira XInput com vendor 0x045E) | Cecil: `Gamepad.current` A/B/X/Y/Start no `Update` da tela (Infinitevania `patch/ivpatch`) |
| Quadro com passadas vazias caras | câmera duplicada esquecida (sem tag, Cinemachine desligado) renderiza antes da principal e paga o pós-processamento | `UA_GL_TRACE` mostra o bloco com `draws 0` + bloom; UnityPy lista câmeras/tags por cena; Cecil desliga o componente no `sceneLoaded`/Start do jogador (Infinitevania: 39 → 20 passadas, ~10 ms de GPU) |
| Engasgos periódicos | `FindObjectsOfType(All)` em `Update` com intervalo (legendas 0,5 s, luzes 1 s) | `UA_PROF` + `pmu-dev profsum --callers FindObjectsOfType`; Cecil pula/espaça a varredura |
| 30 fps com stutter e CPU/GPU sobrando | Unity Android cadencia por relógio sem Choreographer; SDL KMSDRM ignora swap interval 2 | [vsyncpace](unity-cadencia-30fps-kmsdrm.md) |

## Memória
- Texturas RGBA de PC: passo `textures` (ASTC) obrigatório em 1 GB. Meça RSS no log (`[fps] ... rss`).
- Jogo que mantém o mundo inteiro carregado (Graveyard Keeper ~1,4 GB) não cabe em 1 GB sem cirurgia.

## Engasgo durante o jogo: medir cada quadro (Olija, R36S, 07/12/2026)
- Unity antes de 2021.1 no player Android **segue o `vSyncCount`**; jogo que força `vSyncCount=1` a cada quadro
  (Olija: `MLoader.Update`) ignora `UA_FRAME_RATE=<n>` (o ua_host só envolve `targetFrameRate`). Para limitar a 30:
  patch Cecil que troca `set_vSyncCount` por um método que põe `vSyncCount 0` + `targetFrameRate N`, lido do ambiente
  **ao rodar** (comparar sem reconstruir). Exemplo: item (i) de `<ports>/olija/patch/olija-input.cs` (`OLIJA_FPS`).
  Antes, confira se o jogo anda por `Time.deltaTime` (senão 30 fps = câmera lenta): `scripts/dtrefs.sh` lá.
- `UA_FRAME_LOG=/tmp/x.txt` (ua_host do clone local `~/gk/portmaster-unity`, `runtime/host/frames.c`, sem commit):
  tempo de cada quadro + contador de GC, e a cada 50 ms majflt/pswpin/temperatura/CPU/GPU/DDR. Resumo:
  `python <ports>/olija/scripts/framesum.py x.txt <de_s> <ate_s> <alvo_ms>` (histograma, variação quadro a
  quadro, quadros lentos marcados GC/swap/página). Em /tmp (tmpfs), nunca no cartão. O kernel do R36S não tem
  `/proc/self/io`: leitura de arquivo só aparece como falta de página.
- Lição do Olija: o "engasgo" não era GC (zero coletas na fase e nas trocas de cena; os GCs ficam na carga inicial);
  era swap-in da zram + estrangulamento térmico (~80 °C). Meça antes de culpar o GC.
- Jogo Construct convertido para Unity (C2U: `MRuntime`, `MLoader`, event sheets em dados): o motor passa `deltaTime`,
  mas o jogo roda proporcionalmente lento quando o fps cai (Olija a ~28 fps "parece 0,5x"). Ideia em teste: rodar
  `MRuntime.tick` (só lógica) k vezes por quadro desenhado com `deltaTime/k` — item (j) de
  `<ports>/olija/patch/olija-input.cs` (`OLIJA_LOGICHZ`). Não validado ainda (07/12/2026).

## Build de PC Windows com plugins de controle, vídeo em bundle e URP pesado (Tails of Iron, R36S, 08/12/2026)
- `DllNotFoundException: XInputInterface` / `hid.dll` no boot (XInputDotNetPure, HidLibrary): stubs armv7 nossos com o
  mesmo nome (`lib<nome>.so` em `lib/`). XInput lê o evdev e devolve o estado Xbox; hid/setupapi dizem "nenhum dispositivo".
  Fonte pronta: `<ports>/tailsofiron/xinputstub/` (build com NDK r23b, `-Wl,--hash-style=both`; `-nostdlib` não carrega).
- Bundles em `AssetBundles/<plataforma>`: o player Android procura `Android/Android`; renomear `WindowsPlayer` no hook.
- Vídeo (VideoClip) dentro de bundle LZ4: o player Android só toca de bundle **sem compressão** ("could not translate
  archive"); a tela que espera o vídeo fica eterna. `tools/bundleunpack.py` (só stdlib) regrava o bundle sem compressão.
- O build de PC carrega os assets URP de todas as plataformas e usa o de Windows. Comparar `Windows*` com `NintendoSwitch*`
  no `globalgamemanagers.assets` mostra o que o estúdio cortou para console (aqui: luz 2D a 0,15). `tools/urptweak.py`
  troca luz/LUT/render scale dentro do APK sem mudar tamanhos e corrige o CRC: 13 → 19 fps no Mali-G31.
- O `setup/patchscript` **move e apaga** o `*_Data` ao terminar: para refazer o setup, reenviar os dados.
- Jogo grande em 1 GB: `lowmem_scale = 0.5` + `lowmem_block = [6, 6]` (4,6 GB → 432 MB) e zram extra por sessão com
  restauração no launcher (`<ports>/tailsofiron/launcher-patch.py`).

## Cena que para de progredir com o processo vivo (Tails of Iron, RG43H, 10/12/2026)

- Com porta e pausa sem responder, a coleta ao vivo mostrou 8.554 exceções de `SteamUserStats.SetStat` saindo de `ReportStatNode.Update`, antes de completar a atualização da cena.
- Patch em `<ports>/tailsofiron/cecilpatch/offline-stats/`, aplicado ao APK com `cecilpatch/apkreplace.py`. Desliga o envio de estatísticas externas e deixa o chamador gravar os contadores locais. doster00 confirmou que funcionou. O log do reteste teve zero ocorrências desse erro.

## R36S: jogo Unity limitado pela CPU e pelo calor (Tails of Iron, 08/12/2026)

- Antes de mexer em escala/GPU, veja `cat /sys/class/misc/mali0/device/utilisation` e `top -H -o %CPU` no gameplay:
  no Tails of Iron a GPU estava em 30–40% e a UnityMain em 83% → escala 0,75 → 0,6 não mudou nada.
- O R36S tem trip passivo do kernel a **70 °C** (`thermal_zone0/trip_point_0_temp`); jogo Unity pesado roda a 75–83 °C e a CPU
  fica em 1008 MHz (`cpufreq/stats/time_in_state`). Subir a CPU para 1296 MHz não deu nenhum fps a mais, só calor.
- `port_clocks.py` (cópia do Infernax, também em olija/unmetal/gunbrella/torchlight2-nx): no R36S a lista de frequências tem 1368 MHz
  e a condição `top_khz <= 1296000` falha → nunca sobe a CPU; e a retomada após a guarda térmica não devolve a CPU. Na prática é o
  comportamento mais frio; não "corrigir" sem medir ganho.
- Ritmo irregular (quadros 50/67 ms, parece frameskip): `export UA_FRAME_RATE=15` dá 66 ms constantes. No `port.env` gerado pelo
  pmunity a variável precisa de `export` (o launcher só faz `source`). Perfil: `UA_PROF=500` + `touch prof.req`; nomes do libunity
  saem de `nm -C` em `<editor>/PlaybackEngines/AndroidPlayer/Variations/mono/Release/Symbols/armeabi-v7a/libunity.sym.so`.
- Antes de "otimizar" um jogo assim, rode uma sessão de controle: no Tails of Iron o mesmo trecho deu 18,5 ou 22 fps conforme o
  estado do jogo, e um ganho falso de +20% apareceu ao desligar Animators. `UA_DUMP_ANIM_OFF` e a câmera de letterbox
  (`UA_ASPECT`) não mudaram nada. Perfil da UnityMain por área: script `sum3.py`/`sum5.py` descrito em `ports/tailsofiron/STATUS.md`.

## Rota armhf (tag `last-armhf`): o `setup/pmu` também precisa ser da época (08/12/2026, Apple Knight 2)
- `pmu` aarch64 compilado depois da remoção do armhf (`~/gk/pmu-main`, 01/12) recusa no setup: `--target armhf: auto or arm64 (armhf was removed)`.
  Use o de `~/gk/portmaster-unity/tools/port/out/pmu/pmu` (28/11) ou compile o da tag; `pmu port package` compila esse pmu arm64 no
  Docker emulado e leva >20 min no WSL de 4 CPUs. Para testar antes do zip: pasta do port + `ua_host` (`runtime/build.sh`) + `setup/pmu`.
- O `runtime/build.sh` da tag exige `git submodule update --init runtime/thirdparty/libhybris` num worktree novo.

**Okko (15/12/2026), duas armadilhas extras:**
- Rota mono64 (player il2cpp arm64 + Mono aarch64): o FMOD Android tem que ser `arm64-v8a`, não `armeabi-v7a`.
  Hooks copiados de ports armv7 (Infinitevania) precisam escolher a ABI; ver `<ports>/okko/scripts/post_install.sh`.
- Copiar para o cartão o resultado do ensaio (`tools/port/rehearse.sh`) por `tar | ssh` falha em exFAT nos hardlinks
  (banks em `assets/` ↔ `Game_Data/StreamingAssets/`): copie esses arquivos à parte (`okko/scripts/fixlinks.sh`).
  Os arquivos do ensaio são do root: apague a pasta pelo Docker (`okko/scripts/clean-rehearse.sh`).
- Imagem colada embaixo com faixa preta em cima (Okko, 4:3): o jogo de PC chama `Screen.SetResolution` 16:9 pelas
  próprias opções de vídeo. `UA_ASPECT=16:9` no `[runtime]` do port.toml centraliza com barras (60 fps mantidos).
  Ache a chamada com `ilspycmd -t <Classe>` (no WSL precisa `DOTNET_ROOT=$HOME/.dotnet`).
