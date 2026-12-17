# Rotas de port: da engine à ferramenta

Consoles: Linux ARM (RK3562/Mali-G52, RK3326/Mali-G31), só GLES (até 3.2) e Vulkan 1.3 **sem descriptor indexing**,
1–2 GB de RAM, 4× Cortex-A53/A35. Isso decide quase tudo. Veredito primeiro, depois o trabalho.

## Tabela de decisão

| O que o jogo é | Rota | Ferramenta | Estado conhecido |
|---|---|---|---|
| Unity **Mono** (PC Windows/Linux, GOG/Steam) | pmunity rota `android` (player armv7 + doador da mesma versão) | `pmu port check` → doador → `pmu port new` → `package.sh` | **funciona**: Moonlighter, UnderMine, Haiku, Monster Sanctuary, Children of Morta, Graveyard Keeper. Upstream tirou a rota armv7 (tag `last-armhf`, dez/2026): no clone atual, Unity 2017.4+ vai por `mono-arm64`; para armv7 use a tag |
| Unity Mono com build **Linux** | mesma rota, preferir Linux (shaders glcore, sem HLSLcc) | idem | Monster Sanctuary (Linux), Graveyard Keeper (GOG Linux) |
| Unity **IL2CPP só Windows** | **sem rota** | — | Blasphemous 2, Pipistrello, 9 Kings Steam: inviável hoje |
| Unity IL2CPP **macOS universal** (GameAssembly.dylib com fatia arm64) | pmunity **rota Mach-O** (em andamento upstream, nada roda ainda em 14/12/2026): loader Mach-O + libSystem/libc++ no Linux, libunity Android arm64 da mesma versão | `docs/macho-route.md` do pmunity | Dave the Diver (upstream). Confira `appdetails` da Steam: Gestalt não tem Mac |
| Unity **< 5.6** Mono só Windows | **sem rota** (pmunity aceita 5.6+; arm64 só 2017.4+) | — | Battle Chasers GOG (5.5.3p1), 06/12/2026 |
| Unity IL2CPP **APK com arm64** (`lib/arm64-v8a/`) | portgen (`unity6-gles3` ≥2022, `dtr-loader` ≤2021); reserva: pmunity rota `apk` (`ua_host64`) | `apkport plan` (com o **.xapk/.apks inteiro**) → `ferramentas/portgen` | DREDGE (New Game no RG43H pelo `unity6-gles3`; pelo pmunity caiu em .bss/Play Games), 9 Kings (cai em libunity), BALL x PIT |
| Unity APK **só 32 bits** (`armeabi-v7a`, Mono ou IL2CPP) | **pmunity** rota `apk` com `ua_host` armv7 (tag `last-armhf`; firmware precisa de userland armhf). O portgen recusa: os loaders dele só rodam arm64 | `apkport plan` → `pmunity port new <nome> --data <xapk>` | Apple Knight 2 (Unity 6000.5.4f1 IL2CPP armv7, só analisado 08/12/2026) |
| Unity 6 Mono de PC (6000.0–6000.6) | pmunity rota `android` (doador 6000.x Mono armv7) | pmunity 0962e17+ | Linux testado upstream; Windows/D3D11 em Unity 6 sem teste upstream (Raider Kid é o 1º nosso) |
| GameMaker **VM** (`data.win` com CODE/VARI/FUNC) | gmloader-next | runtime de um port PortMaster da mesma versão (ex.: Deltarune) | Skelethrone (montado), Swords of Ditto (roda no RG52) |
| GameMaker **YYC** (sem CODE) | **sem rota pelo PC** (a lógica está no .exe x86); procure a versão de **Switch** (linha abaixo) ou Android | ver [switch-nso-nativo](entries/switch-nso-nativo.md) | Crypt Custodian: jogável pela versão de Switch. Berserk Boy, Death's Gambit: sem rota com o que temos |
| **Switch AArch64** (NSP/XCI/NSZ da própria cópia) | NSO originais sobre runtime Linux ARM64 por jogo. **OpenGL/EGL da NVIDIA** (`subsdk*` = `opengl`): runtime NextOS/PortCompat (GPL3) + substituições num `build.py` próprio. **NVN**: host DroidPlay → Vulkan ou NVN → GLES2 por jogo | `tools/switch/{nsz2nsp,swpkg}.py`; [switch-nso-nativo](entries/switch-nso-nativo.md), [switch-opengl-runtime-nextos](entries/switch-opengl-runtime-nextos.md) | **funciona**: Aggelos (RG43H), Crypt Custodian (RG43H e R36S). Well Dweller (RG43H e R36S): runtime derivado do Crypt Custodian, com NSO ZBIC, em validação. NVN: Animal Well ~20 fps (encerrado) |
| APK Android nativo (.so) | loader próprio (so_util + shims, base NextOS) | `apkport` (`so_loader`) | Well Dweller (wdloader arquivado), Hades (hdloader), FIFA (adaptador) |
| Godot / LÖVE | runtime do PortMaster (Godot 4: `godot_<versão exata>.squashfs` + Westonpack `crusty_x11egl` + `opengl3_es`) | `apkport scaffold`; Switch com RomFS = `project.pck` também (ver `entries/godot4-pck-switch-no-mali.md`) | Primal Planet (pck da Switch) jogável no RG43H por captura (09/12/2026) |
| Defold | `dmengine` Linux ARM64 oficial + Weston | ver `entries/defold-weston-dmengine.md` | Level Devil funciona |
| Windows **x86 32 bits** D3D8/9 (Clickteam, etc.) | box86 + Wine i386 + Weston/Xwayland | ver `entries/wine-no-darkos.md` | Lone Fungus abre e desenha (pausado) |
| Windows x86-64 **D3D11** | box64 + Wine + DXVK/wined3d | — | não realista no Mali (sem BC, sem descriptor indexing, RAM) |
| Windows **D3D12** | box64 + Wine + **vkd3d upstream** (não o VKD3D-Proton) se o jogo não usar bindless; apresentação precisa de ponte xlib→`VK_KHR_display` (o Mali do RK3562 só tem display/headless) | — | Animal Well: vkd3d 1.2 aceita dispositivo, root signature e as 45 PSOs no RG43H (30/11); nada desenhado ainda (`entries/vulkan-descriptor-indexing.md`) |
| Windows **x86-64, engine própria C/C++** (sem Unity/.NET/VM), .exe pequeno, render próprio | recompilação estática x86-64→C no aparelho + runtime SDL2/GLES por jogo (troca CRT, plataforma e wrappers de render do jogo) | Recomp-Framework (NightSight, MIT) como base; modelo em `entries/recomp-estatica-pc-x86-64.md` | Animal Well PortMaster (bread, 30/11/2026) publicado; meses-homem por jogo, só versão de .exe fixa |
| Jogo já recompilado para ARM + Wine armhf | Wine 4 armhf + Westonpack | ver `entries/wine-no-darkos.md` | Diablo II RUS roda |
| Recompilação estática (Xbox, Wii, GC, PS2, arcade) | projeto dedicado ou recomp da comunidade | WiiCompiled/vgx, xboxrecomp, ps2-port-engine | NSMBW roda no RG43H; Burnout 3 lento (CPU); DKCR em andamento. Rotas da NextOS (`ref/nextos-guia-xbox.md`): Xbox = XBE Recomp (TGP482, MIT) + GLES 2; Xbox 360 = XenonRecomp/ReXGlue/UnleashedRecomp + Vulkan (sem bindless no G31). Nenhum Xbox em RK3326 por pacote pronto (só Fable em laboratório, ~10,6 fps). Executável recompilado nunca é distribuível |
| Port NextOS/PortMaster de terceiros com defeito | corrigir launcher/ambiente, não o binário fechado | shims LD_PRELOAD | GoW, Wario (rg52rot), RDR Revolver (libEGL), KI (kifix), MH3 |
| Pacote com licença/ativação (OldBits) | **não mexer** no binário | só `oldbits.env` | I-Ninja, Black, RE4 |

## Unity pelo pmunity (rota mais usada)

Upstream `wild1walker/portmaster-unity`; cópia em uso no WSL `~/gk/portmaster-unity` (faça `git pull` antes; recompile o
`pmu` se o clone avançou). Venv `~/gk/venv` (UnityPy). Passos:

1. Extraia o jogo **com Python** (o `unzip` pulou subpastas em instaladores GOG). Instalador Inno: `innoextract`.
2. `pmu port check <pasta>` → rota, doador, shaders, texturas, plugins, Rewired, FMOD. Guarde a saída no port.
3. **Doador** = APK vazio da mesma versão do Unity (Mono armv7). Receita: `<ports>/graveyard-keeper/donors/receita/LEIA.md`
   (Unity Hub + Android Build Support; API 19 + Gradle; `.android` separado se o `debug.keystore` não abrir no JDK 8;
   2019.x pode exigir `NET_Standard_2_0`). Doadores prontos ficam em `<ports>/<port>/donors/`.
4. `pmu port new` → `port.toml`. Ajustes típicos: `textures` ASTC em 1 GB, `data_path`, asmpatch auto, `UA_PAD_NAME`.
5. Ganchos (`hooks/post_install.sh`, `pre_convert`, `post_convert`) para: libs FMOD, prefs de resolução, patches Cecil.
6. Empacote (zip sem jogo). O jogador põe o jogo em `gamedata/`; o setup converte no console (pode levar de 15 min a 1 h).

Problemas recorrentes e correções: `entries/unity-pmunity-armadilhas.md`.

## Antes de prometer qualquer coisa

- RAM: meça RSS no PC/console. ~1,4 GB não cabe em 1 GB (Graveyard Keeper); GameMaker lê o `game.droid` inteiro.
- CPU: A53 fica ~5–8× abaixo de um desktop; recomps com GPU emulada/traduzida na CPU tendem a ficar presos aí.
- GPU: sem texturas BC (precisa ASTC), sem descriptor indexing, GLES 3.2 máximo.
- glibc: binários distribuídos para ArkOS genérico ≤ 2.30; dArkOS atual tem 2.41 (Debian 13).
