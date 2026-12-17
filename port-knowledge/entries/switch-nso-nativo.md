# Jogo de Switch rodando nativo (NSO ARM64) num console Linux ARM

O código de um jogo de Switch já é AArch64. Em vez de emular, carrega-se o `main`/`sdk` (NSO) no processo, troca-se o
Horizon por um host (serviços `fs`, `hid`, `audren`, `vi`, `nvdrv`…) e traduz-se a API gráfica NVN. Nos nossos consoles
isso é a única rota de Switch plausível: emuladores (yuzu/Ryujinx/Citron) não cabem em 4× A53 com 2 GB.

- Escopo observado: análise de 01/12/2026 para Animal Well (RG43H Pro, RK3562, Mali-G52, 2 GB, dArkOS 1.13, kernel com
  VA de 39 bits). Atualizado em 03/12/2026: a rota já roda jogos (tabela abaixo).
## Onde estamos (03/12/2026)

| Jogo (engine, API gráfica) | Resultado | Projeto |
|---|---|---|
| Aggelos (Clickteam, OpenGL NVIDIA) | **jogável no RG43H, confirmado pelo usuário**; 30 fps (ritmo do jogo), RSS 330–430 MB; R36S ~14–20 fps na floresta | `aggelos` |
| Crypt Custodian (GameMaker 2024.4 YYC, OpenGL NVIDIA) | **jogável no RG43H** (~56 fps) **e no R36S** com `CC_DRAWSKIP=1` (~47 passos/s), aprovado | `crypt-custodian` |
| Gunbrella (GameMaker YYC, OpenGL NVIDIA) | R36S: introdução jogável por captura no 1.º dia (runtime do CC + applet v8); GPU/calor ~21 fps; ver [GPU por draw](gpu-por-draw-shaders-do-jogo.md) | `gunbrella` |
| UnMetal 1.2.0 (engine própria Unepic `bwin`, OpenGL NVIDIA, sem `subsdk1`) | runtime do Gunbrella compilado sem mudança de código (só `ORDER` sem `subsdk1` no `prepare.py`); aparelho não testado (07/12) | `unmetal` |
| Torchlight II (Runic/Ogre, NVN, 64 shaders GLSLC soltos) | R36S: título/menus/criação a 6–8 q/s em 640x360 com malisx2; fase não carrega (OOM, heap >1,3 GB); x18/glibc, leitura de 1 GB e trava da libmali em [droidplay-linux-armadilhas](droidplay-linux-armadilhas.md) | `torchlight2` |
| Animal Well (engine própria, NVN) | imagem no RG43H ~20 fps; R36S ~9 q/s; rota encerrada (já há port PortMaster) | `animal-well` |
| 20XX (OpenGL NVIDIA, terceiros) | só leitura das fontes | [portlandia](switch-recomp-nativo-portlandia.md) |

**Antes de tudo, olhe o RomFS:** se for só um `project.pck` (magia `GDPC`), o jogo é Godot e roda no runtime Godot do PortMaster, sem NSO/NVN
(Primal Planet, 09/12/2026: [godot4-pck-switch-no-mali](godot4-pck-switch-no-mali.md)).

**Triagem em uma linha:** `subsdk*` com `opengl` + `eglGetProcAddress` → reaproveitar o runtime NextOS (dias; ver
[switch-opengl-runtime-nextos](switch-opengl-runtime-nextos.md)). NVN → catálogo de shaders por jogo (semanas, ritmo baixo no Mali).

### FNA3D com imports de EGL e renderizador NVN

No Absolum v655360, o executável importa EGL, mas os nomes de função NVN, a referência ao driver FNA3D_Driver_NVN.cpp e shaders.nx.bin identificam o renderizador ativo. A camada SDL3 explica a presença de EGL. O NextOS com ganchos EGL chegou ao SDK, enquanto o DroidPlay Linux/Vulkan com o perfil do Absolum e 182 shaders GLSLC traduzidos abriu o título no RG43H Pro. Na troca de versão, identifique novamente os subsdk pelo conteúdo: o módulo de vídeo do Absolum mudou de slot. Ver <ports>/absolum/STATUS.md.

### Unity com shaders NVN em AssetBundles

Em builds Unity anteriores a 2019.3, o subprograma Switch pode carregar uma etapa NVN por blob, com cabeçalho de 0x10 bytes. O leitor Unity do `shader_split.py` do DroidPlay abre UnityFS, descomprime os subprogramas e identifica a etapa pelo `m_ParsedForm`. O `map.tsv` informa o bundle, o membro serializado, o nome do shader e a variante. No Graveyard Keeper 2018.3.6f1, esse caminho permitiu selecionar um fragmento pelo hash, traduzi-lo com `spv_build.py` e validar a saída com `spirv-val --target-env vulkan1.1`. Evidência em `<ports>/graveyard-keeper/ESTADO.md`.

## Famílias conhecidas


| Família | O que traz | Estado para nós |
|---|---|---|
| Loader de terceiro dentro de um APK (Well Dweller) | `lib*_loader.so` com `nn::*` implementado e GLES3; carregamos o `.so` com gmloader-next | rodou ~60 fps no RG52 (08/11/2026), sem confirmação de tela — [arquivo do wdloader](../../archives/welldweller-wdloader/ARQUIVO.md) |
| Runtime por jogo empacotado (NextOS CotM v1.0.7) | NVN → GLES2 específico de um jogo | instalação validada pela NextOS no dArkOS; não é genérico |
| Loader NextOS por jogo (adaptador PORTLANDIA: 20XX, T2, Animal Well) | ELF AArch64 que mapeia os NSO originais e trata `svc`/TLS por `brk`; EGL/GL da NVIDIA ou NVN → GLES2; fontes GPL3 no pacote | fontes lidas 02/12/2026, não rodou por nós; autor: `testing`; ver [switch-recomp-nativo-portlandia](switch-recomp-nativo-portlandia.md) |
| [nxnative](https://github.com/seedds/nxnative) (MIT) e [DroidPlay Core](https://github.com/enjoyerofslop/droidplay-core) (MIT, Android) | reescritor de NSO + host que substitui o Horizon + NVN → Metal (Mac/iPhone) ou → Vulkan (Android); perfis por jogo em `dm/games/<titleid>/` | **sem host Linux ARM64**; o host Android/Vulkan é o ponto de partida; precisa ser portado para KMS/DRM + Vulkan do libmali |

- **GameMaker YYC no Switch** (Crypt Custodian 1.0.3, 02/12/2026): o `main` é o runner YYC inteiro, já AArch64 (código `gml_*` + runner
  da mesma versão), e o `subsdk0` é `opengl` com EGL + GLES via `eglGetProcAddress`; shaders do `game.win` em GLSL ES. É a mesma família do
  Aggelos (Clickteam) e bem mais curta que traduzir o YYC x86-64 do PC. Vale para outros GameMaker YYC sem build Android/Linux (Berserk Boy,
  Death's Gambit): procure a versão de Switch antes de pensar em recompilação.
- NSZ (NCZ comprimido) → NSP exato sem chaves: [`tools/switch/nsz2nsp.py`](../../tools/switch/nsz2nsp.py); conferir com `swpkg.py nsp --hash`.
- Entrada e limite: os NCAs são cifrados. Não decifrar com chaves baixadas (ver [proteção e licença](protecao-e-licenca.md)).
  O usuário traz ExeFS/RomFS extraídos do próprio console; o projeto confere com
  [`tools/switch/swpkg.py`](../../tools/switch/README.md) (`nsp` sem chaves; `exefs`/`nso` no extraído).
- Teste que decide a versão: build-id do `main` (`swpkg.py nso`) igual ao do perfil/runtime. Versão diferente = endereços,
  patches e shaders do perfil não valem.
- Orçamento de memória: imagem = text+ro+data+**bss** de todos os módulos (o `.bss` pode ser enorme: Animal Well ~537 MB
  segundo o perfil do nxnative) + heap do jogo + texturas. Reserva virtual (3,5 GB no perfil do Animal Well) não é RAM;
  com 39 bits de VA ela cabe, mas meça RSS no aparelho. BC: Mali-G52 não tem; o DroidPlay descomprime na CPU, o que
  aumenta RAM (relatam 4,3 GB contra 2,4 no Mac em Mario Kart 8 num Mali-G715).
- Ordem de trabalho (uma fase por vez): ExeFS conferido → mapear NSOs e relocar → reescrita (SVC, `tpidrro_el0`) →
  `nnMain` chega aos serviços → `vi`/janela → NVN: dispositivo, shaders (BNSH → SPIR-V) e primeiro quadro em
  VK_KHR_display ([uma instância só](vulkan-display-uma-instancia.md), [WSI no dArkOS](vulkan-wsi-dsi.md)) → áudio → controle → saves.
- Limites: shaders Switch passam por Ryujinx.Graphics.Shader no build (.NET no PC/WSL, não no console). Recursos Vulkan
  exigidos pelo host Android (descriptor indexing, formatos) ainda não auditados contra o Mali-G52
  ([descriptor indexing](vulkan-descriptor-indexing.md)).
- **Host feito para bionic rodando na glibc** (DroidPlay → Linux, RG43H 01/12/2026): o `pthread_exit` da glibc desenrola a pilha por DWARF
  (`_Unwind_ForcedUnwind`) e cai em quadros do guest/gate → SIGSEGV em `libgcc_s` quando uma thread do jogo sai. Correção: `setjmp` na função da
  thread do host e `longjmp` na saída, retornando normalmente (`animal-well/src/dmlinux/apply-patches.py`). Compilar com `-D__ANDROID__` (caminho x18),
  `-march=armv8-a` (A53 sem LSE), runtime do gcc 14 do trixie. O x18 sobreviveu à glibc no autoteste e em 90 s de jogo.
- Medido: Animal Well 1.0.10 no RG43H com backend NVN nulo = 60 fps de lógica, RSS 602 MB (bss de 536 MB quase todo não tocado).
- Imagem (RG43H 01/12/2026): front próprio com VK_KHR_display na única instância do replay (`animal-well/src/dmlinux/front_linux.c`); shaders do jogo
  traduzidos no PC (shader_split + spv_build, .NET 10); `DM_VK_POOL=0` obrigatório no Mali ([nullDescriptor + textureSize](mali-nulldescriptor-texturesize.md)).
- **Unity 2020.3 (Switch) → SPIR-V já funciona sem ajuste** (Infernax 05/12 e Chained Echoes 06/12, 2020.3.36f1): 3.551 e 3.870 shaders, 0 falhas.
  Script pronto para copiar (troque `port`, `DM_GAME`): `<ports>/chained-echoes/scripts/wsl/shaders-ce.sh` (split → `build/nvn/pkg`,
  spv → `build/nvn/spv`; ~10 min no WSL de 4 CPUs). Perfil precisa de `shader_groups	/Data/=data`. No exFAT a pasta spv ocupa ~1,7× (129 → 223 MB).
  Copie com `tar | ssh tar -x` (um fluxo), não scp de 9 mil arquivos.
  Animal Well: abertura na tela a ~20 fps (lógica sozinha fazia 60).
- Som (DroidPlay → ALSA): `DM_AUDIO=1`, e chamar o render do host em quanta inteiros de 5 ms (240 quadros a 48 kHz); um pedido maior volta com a sobra em
  zeros sem consumir a fila e o jogo inteiro anda mais devagar (relógio 0,861 com o período de 1114 do plug do dArkOS). `animal-well/src/dmlinux/coreaudio_alsa.c`.
- Fonte: `<ports>/animal-well/STATUS.md` e `experiments/2026-12-01-switch-nsp.md`.

- Cenário invertido com HUD legível (Absolum, RG43H 04/12/2026): use o perfil por passagem para localizar o primeiro draw que amostra a cena já renderizada e a compõe antes do HUD. Teste a reflexão de V somente no shader desse draw, com diretório de shaders e save temporários. Compare uma captura KMS da fase antes/depois. No Absolum, isso corrigiu cenário e personagens na primeira fase com o HUD preservado. Evidência e versão dos shaders em `<ports>/absolum/STATUS.md`.

## audren REV11, recording state e captura GL no R36S (UnMetal, 07/12/2026)
- `AUDREN_REVISION_UNSUPPORTED detail=0x3b564552` = REV11 ("REV;"). Tratar como REV12 (mesmos layouts; REV12 só soma
  estatística de compressor e reset de splitter). Patch pronto: `<ports>/unmetal/src/tools/build.py` (bloco "audren REV11").
- `UNIMPLEMENTED_IPC_COMMAND 0x43` em EP_APP_FUNCTIONS = `SetGamePlayRecordingState`: responder ok.
- Captura no R36S (kmsgrab não serve): `CC_GLSHOT=1` **e** `AGG_ENV=XX_CAPTURE=1`; o `xx_capture_frame` original descarta
  o quadro em silêncio se o jogo deixou erro GL na fila — esvaziar `glGetError` antes do `glReadPixels` (mesmo build.py).

## DroidPlay Vulkan: imagem invertida e render passes partidas (Absolum, 08/12/2026)

- O backend Vulkan do DroidPlay (f9c4792d) ignora `nvnCommandBufferSetViewportSwizzles`; jogos FNA3D (origem inferior esquerda + NEGATIVE_Y) saem com partes de ponta-cabeça. Correção: aplicar NEGATIVE_Y como viewport invertido em `draw_dyn_state` (patch em `<ports>/absolum/build/w/patch-vpswz.py`). Não troque shaders nem a apresentação do front para compensar.
- Para ver o gargalo: `prof_now`/`dump_now` ao lado de `DM_DUMP_DIR`. "N passes continued after a cut" alto, com pedaços de 1 draw a ≥0,5 ms, indica recomeço de passagem (load/store no tiler Mali). Para achar o op que corta, registre `h.op` antes de `rp_end()` no laço de `mtl_exec` (patch em `build/w/patch-keep.py`). No Absolum o corte vem de `OP_BARRIER`, uma barreira por lote do SpriteBatch.
- **Barreira adiada** (`<ports>/absolum/build/w/patch-bardefer.py`, aplica em `gfx_vk.c` + `gfx_vk_draw.inc`): `OP_BARRIER` com passagem ativa só marca pendente; em `vk_draw_`, depois de `stage_textures` e antes de `rp_prepare_`, a passagem só é encerrada se uma textura/imagem do draw for alvo dela (mesmo `vtex` ou mesmo `store`; textura não resolvida conta como acerto). `DM_VK_BAR_DEFER=0` volta ao antigo. Absolum RG43H 640x360: cena de 39 pedaços/43 ms para 5 pedaços/24,5 ms, GPU do quadro 54→29 ms, 14–17→25–33 FPS, imagem íntegra. Serve a qualquer jogo FNA/XNA (SpriteBatch) no replay Vulkan.
- Os 5 pedaços que sobram são o envio de bloco a cada 64 draws (`DM_VK_MID_DRAWS`). **Não aumente para 512 em Mali**: submissão de ~1 s de GPU, jogo a 1 FPS.
- malisx2 0.5.1 do dArkOS 1.13 (`DARKOS_VULKAN=malisx2`) no mesmo teste: ~76 µs por draw contra ~80 µs do libmali, passagem de 1 draw mais cara (1,4 contra 1,0 ms) → sem ganho para este tipo de jogo.
- Separar custo fixo por draw de custo por pixel: medir a mesma cena em 2–3 resoluções (`DM_DISPLAY_W/H`) e ajustar `a + b·pixels` por draw. Absolum/G52: ~28 µs fixos por draw (job do Mali JM), então ~300 draws custam ~8 ms em qualquer resolução. `perfoc` mudou ~3%. Lentidão irregular com submissões de 200–300 ms = swap (veja `pswpin`), não GPU. Script: `<ports>/absolum/build/w/bench.sh`.

## Extrair NSZ base + update (BKTR) sem o `gk_out` pronto (14/12/2026, Graveyard Keeper)
- `nsz -D` (pip `nsz` num venv) → NSP; `hactool -t pfs0 --outdir` → NCAs. O hactool 1.4 aborta com chave de 17 bytes de um
  `prod.keys` novo: filtrar só valores de 32/64/512 hex (`<ports>/graveyard-keeper/experiments/switch-t2/keys-hactool.py`).
- ExeFS do update: `--titlekey=<tik+0x180> --basefake --exefsdir=…` na NCA de programa do update.
- RomFS mesclado: `--basenca=<NCA base> --romfsdir=<pasta>` na NCA do update. **`--romfs=arquivo` não grava nada em
  "Patch RomFS"** (sai "Done!" sem arquivo), e `--baseromfs` com o nível final falha ("directory cache"). As duas title keys
  vão num `title.keys` (`rights_id(tik+0x2a0) = titlekey`) dentro de um HOME temporário (`03-romfs-merge.py` na mesma pasta).
  Depois `mkromfs.py` (árvore do Battle Chasers) gera a imagem que o runtime NextOS entrega ao `MountRom`.
- Não imprimir a saída inteira do hactool: ela mostra a title key decifrada e os avisos listam valores de chaves.

## Carregador T2 (NVN→GLES) num Unity 2018/SDK 7: barreiras e tradutor (14/12/2026, Graveyard Keeper)

Código em `<ports>/graveyard-keeper/experiments/switch-t2/build/` (runtime `native-gk` = `native-pipi` + trocas com `.before-*`).
- **Serviços que o Pipistrello não usava:** `csrng` 0 (getrandom), `aoc:u` 3 (0 DLC), `pl:u` (shm 0x1100000; fonte livre no offset 8,
  `pl_gk.h`), applet **PlayerSelect 0x10** (`applet_gk.h`: PopOutData = UiReturnArg 0x18 com o uid de laboratório), IProfile 10/11
  (foto do perfil: um JPEG baseline 8x8 de 141 B montado à mão basta).
- **NVN window builder do SDK 7**: +0x10 contagem, +0x18 texturas, +0x28 intervalo−1 (lido dos setters do sdk). Controle de shader 0x850.
- `T2_GPU_PIPELINE=0` quando aparece `NVN_COMMAND_REUSE_BEFORE_COMPLETION`.
- **Resolução em dock no Unity Switch**: há duas funções. A de `SetResolution` (lê cmd 60) não decide os alvos; quem decide é a de
  render (1280x720, dock/boost → 1920x1080 com `ORR #0x780` + `MOVZ #0x438`). Procure as duas com MOVZ 1920/1080 (`find-dock-movz.py`)
  e troque as duas; mesmo assim a UI pode continuar em 1920x1080 (imagem "gigante") — falta achar uma terceira.
- **Tradutor Maxwell** (`translator.py`): TEXS por inteiro (segundo o yuzu; sampler = 128+32*slot); IMNMX; FSET imm; XMAD completo;
  **LDC: banco nos bits 40:36 e offset com sinal nos bits 35:20** (o `cbuf()` comum lê 38:34 e erra o banco); **BRX** = switch do
  compilador: `LDC Rx, c1[Ry]` + `BRX Rx - k`, tabela de offsets no cb1 embutido (últimos 256 B do código); alvo = próxima
  instrução + offset + valor, relativo ao início do programa (após o SPH). Textura 3D de profundidade 1 pode ser amostrada como 2D.
- Validação: `glslangValidator` no WSL em todo `out/*.vert|frag` (`val.sh`) antes de compilar o catálogo.
