# Port routes: from engine to tool

Devices: Linux ARM (RK3562/Mali-G52, RK3326/Mali-G31), GLES only (up to 3.2) and Vulkan 1.3 **without descriptor indexing**,
1–2 GB of RAM, 4× Cortex-A53/A35. That decides almost everything. Verdict first, work second.

## Decision table

| What the game is | Route | Tool | Known state |
|---|---|---|---|
| Unity **Mono** (PC Windows/Linux, GOG/Steam) | pmunity `android` route (armv7 player + donor of the same version) | `pmu port check` → donor → `pmu port new` → `package.sh` | **works**: Moonlighter, UnderMine, Haiku, Monster Sanctuary, Children of Morta, Graveyard Keeper. Upstream dropped the armv7 route (tag `last-armhf`, Dec 2026): in the current clone, Unity 2017.4+ goes through `mono-arm64`; for armv7 use the tag |
| Unity Mono with a **Linux** build | same route, prefer Linux (glcore shaders, no HLSLcc) | same | Monster Sanctuary (Linux), Graveyard Keeper (GOG Linux) |
| Unity **IL2CPP Windows only** | **no route** | — | Blasphemous 2, Pipistrello, 9 Kings Steam: not feasible today |
| Unity IL2CPP **macOS universal** (GameAssembly.dylib with an arm64 slice) | pmunity **Mach-O route** (in progress upstream, nothing runs yet as of 2026-12-14): Mach-O loader + libSystem/libc++ on Linux, Android arm64 libunity of the same version | pmunity `docs/macho-route.md` | Dave the Diver (upstream). Check Steam `appdetails`: Gestalt has no Mac build |
| Unity **< 5.6** Mono Windows only | **no route** (pmunity accepts 5.6+; arm64 only 2017.4+) | — | Battle Chasers GOG (5.5.3p1), 2026-12-06 |
| Unity IL2CPP **APK with arm64** (`lib/arm64-v8a/`) | portgen (`unity6-gles3` ≥2022, `dtr-loader` ≤2021); fallback: pmunity `apk` route (`ua_host64`) | `apkport plan` (with the **whole .xapk/.apks**) → `extras/portgen` | DREDGE (New Game on the RG43H via `unity6-gles3`; via pmunity it crashed in .bss/Play Games), 9 Kings (crashes in libunity), BALL x PIT |
| Unity APK **32-bit only** (`armeabi-v7a`, Mono or IL2CPP) | **pmunity** `apk` route with armv7 `ua_host` (tag `last-armhf`; firmware needs an armhf userland). portgen refuses: its loaders only run arm64 | `apkport plan` → `pmunity port new <name> --data <xapk>` | Apple Knight 2 (Unity 6000.5.4f1 IL2CPP armv7, analyzed only, 2026-12-08) |
| Unity 6 PC Mono (6000.0–6000.6) | pmunity `android` route (6000.x Mono armv7 donor) | pmunity 0962e17+ | Linux tested upstream; Windows/D3D11 on Unity 6 untested upstream (Raider Kid is our first) |
| GameMaker **VM** (`data.win` with CODE/VARI/FUNC) | gmloader-next | runtime from a PortMaster port of the same version (e.g. Deltarune) | Skelethrone (assembled), Swords of Ditto (runs on the RG52) |
| GameMaker **YYC** (no CODE) | **no route from PC** (the logic is in the x86 .exe); look for the **Switch** version (row below) or Android | see [switch-nso-native](entries/switch-nso-native.md) | Crypt Custodian: playable from the Switch version. Berserk Boy, Death's Gambit: no route with what we have |
| **Switch AArch64** (NSP/XCI/NSZ from your own copy) | original NSOs on a per-game Linux ARM64 runtime. **NVIDIA OpenGL/EGL** (`subsdk*` = `opengl`): NextOS/PortCompat runtime (GPL3) + replacements in a dedicated `build.py`. **NVN**: DroidPlay host → Vulkan, or NVN → GLES2 per game | `tools/switch/{nsz2nsp,swpkg}.py`; [switch-nso-native](entries/switch-nso-native.md), [switch-opengl-runtime-nextos](entries/switch-opengl-runtime-nextos.md) | **works**: Aggelos (RG43H), Crypt Custodian (RG43H and R36S). Well Dweller (RG43H and R36S): runtime derived from Crypt Custodian, with ZBIC NSO, being validated. NVN: Animal Well ~20 fps (closed) |
| Native Android APK (.so) | own loader (so_util + shims, NextOS base) | `apkport` (`so_loader`) | Well Dweller (wdloader archived), Hades (hdloader), FIFA (adapter) |
| Godot / LÖVE | PortMaster runtime (Godot 4: `godot_<exact version>.squashfs` + Westonpack `crusty_x11egl` + `opengl3_es`) | `apkport scaffold`; Switch with RomFS = `project.pck` too (see `entries/godot4-pck-switch-on-mali.md`) | Primal Planet (Switch pck) playable on the RG43H by capture (2026-12-09) |
| Defold | official Linux ARM64 `dmengine` + Weston | see `entries/defold-weston-dmengine.md` | Level Devil works |
| Windows **x86 32-bit** D3D8/9 (Clickteam, etc.) | box86 + Wine i386 + Weston/Xwayland | see `entries/wine-on-darkos.md` | Lone Fungus opens and draws (paused) |
| Windows x86-64 **D3D11** | box64 + Wine + DXVK/wined3d | — | not realistic on Mali (no BC, no descriptor indexing, RAM) |
| Windows **D3D12** | box64 + Wine + **upstream vkd3d** (not VKD3D-Proton) if the game does not use bindless; presentation needs an xlib→`VK_KHR_display` bridge (the RK3562 Mali only has display/headless) | — | Animal Well: vkd3d 1.2 accepts the device, root signature and the 45 PSOs on the RG43H (2026-11-30); nothing drawn yet (`entries/vulkan-descriptor-indexing.md`) |
| Windows **x86-64, own C/C++ engine** (no Unity/.NET/VM), small .exe, own renderer | static x86-64→C recompilation on the device + a per-game SDL2/GLES runtime (swaps the CRT, platform and the game's render wrappers) | Recomp-Framework (NightSight, MIT) as a base; model in `entries/static-recomp-pc-x86-64.md` | Animal Well PortMaster (bread, 2026-11-30) published; person-months per game, only for a fixed .exe version |
| Game already recompiled for ARM + armhf Wine | Wine 4 armhf + Westonpack | see `entries/wine-on-darkos.md` | Diablo II RUS runs |
| Static recompilation (Xbox, Wii, GC, PS2, arcade) | dedicated project or a community recomp | WiiCompiled/vgx, xboxrecomp, ps2-port-engine | NSMBW runs on the RG43H; Burnout 3 slow (CPU); DKCR in progress. NextOS routes (`ref/nextos-guia-xbox.md`): Xbox = XBE Recomp (TGP482, MIT) + GLES 2; Xbox 360 = XenonRecomp/ReXGlue/UnleashedRecomp + Vulkan (no bindless on the G31). No Xbox on RK3326 from a ready-made package (only Fable in the lab, ~10.6 fps). A recompiled executable is never distributable |
| Third-party NextOS/PortMaster port with a defect | fix the launcher/environment, not the closed binary | LD_PRELOAD shims | GoW, Wario (rg52rot), RDR Revolver (libEGL), KI (kifix), MH3 |
| Package with a license/activation | **do not touch** the binary | only the options the author exposes | — |
| APK with PairIP, repack, subscription/account gate, Play Integrity, DRM or online activation | **stop the route**: only original, unmodified copies supplied by the user are supported | see `entries/protection-and-licensing.md` | — |

## Unity through pmunity (the most used route)

Upstream `wild1walker/portmaster-unity`; copy in use in WSL at `~/gk/portmaster-unity` (run `git pull` first; rebuild
`pmu` if the clone moved). Venv `~/gk/venv` (UnityPy). Steps:

1. Extract the game **with Python** (`unzip` skipped subfolders in GOG installers). Inno installer: `innoextract`.
2. `pmu port check <folder>` → route, donor, shaders, textures, plugins, Rewired, FMOD. Keep the output in the port.
3. **Donor** = empty APK of the same Unity version (Mono armv7). Recipe: `<ports>/graveyard-keeper/donors/receita/LEIA.md`
   (Unity Hub + Android Build Support; API 19 + Gradle; separate `.android` if `debug.keystore` does not open on JDK 8;
   2019.x may require `NET_Standard_2_0`). Ready-made donors live in `<ports>/<port>/donors/`.
4. `pmu port new` → `port.toml`. Typical adjustments: `textures` ASTC on 1 GB, `data_path`, auto asmpatch, `UA_PAD_NAME`.
5. Hooks (`hooks/post_install.sh`, `pre_convert`, `post_convert`) for: FMOD libs, resolution prefs, Cecil patches.
6. Package (zip without the game). The player puts the game in `gamedata/`; the setup converts it on the console (it can take 15 min to 1 h).

Recurring problems and fixes: `entries/unity-pmunity-pitfalls.md`.

## Before promising anything

- RAM: measure RSS on the PC/console. ~1.4 GB does not fit in 1 GB (Graveyard Keeper); GameMaker reads the whole `game.droid`.
- CPU: an A53 runs ~5–8× below a desktop; recomps with a GPU emulated/translated on the CPU tend to get stuck there.
- GPU: no BC textures (needs ASTC), no descriptor indexing, GLES 3.2 at most.
- glibc: binaries distributed for generic ArkOS ≤ 2.30; current dArkOS has 2.41 (Debian 13).
