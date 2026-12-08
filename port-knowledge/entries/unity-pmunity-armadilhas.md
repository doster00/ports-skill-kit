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
- Executar `pmu` baixado de release de terceiro foi barrado pelo sistema de permissões: compile local.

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
| Cursor na tela e "controle não identificado" com `UA_POINTER=1` | modo ponteiro toma lstick/d-pad/A/B | `UA_POINTER_MOVE=none UA_POINTER_BUTTONS=none UA_POINTER_CURSOR=0` (mantém `Mouse.current` não nulo) |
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
