# Credits

## This kit

- **doster00**: skill, knowledge base, router, tools in `tools/`, `apkport`, `portgen`, `forceclose`, `port-template`.
  Work done with the help of coding agents (Claude Code and Codex).

| Tool | Author | Origin |
|---|---|---|
| `tools/handheld/handheld.py` | doster00 | shared device data collection (Nov 2026) |
| `tools/switch/swpkg.py`, `nsz2nsp.py` | doster00 | Switch triage |
| `tools/switch/nvn_extract_src.py`, `nvn_glslc_to_gles.py` | doster00 | NVN shader work |
| `tools/recomp/pe_triage.py`, `yyc_scan.py` | doster00 | PC/GameMaker triage |
| `tools/device/exitwatch.py`, `framesum.py`, `raw2png.py` | doster00 | device-side helpers |
| `tools/gpu/vkmemlog` | doster00 | Vulkan memory logging |
| `apkport`, `portgen`, `forceclose`, `port-template` | doster00 | see each README |

## Third parties: projects the tools and the base use or studied

No code from these projects ships in this kit, except where marked with its license. Get them from their official sources.

| Project | Author(s) | Where it fits |
|---|---|---|
| PortMaster (launcher, `control.txt`, gptokeyb2, pugwash) | PortMaster team | packaging and controls of every port |
| ArkOS / dArkOS | christianhaitian; RK3562 fork (RG52/RG43) by mamaich | target firmware |
| portmaster-unity (pmunity, `ua_host`) | wild1walker (original); fork by ruslan-k | PC and APK Unity route |
| gmloader / gmloader-next | JohnnyonFlame and PortMaster contributors | GameMaker VM route; `portgen` ships its GPL-2.0 license in `templates/gamemaker/game/licenses/` |
| nextos_ports_android, 20XX/PORTLANDIA/T2 adapters, Switch runtimes | NextOS Ports (github.com/NextOs-Ports; author "testing" and team), GPL-3.0 | APK and native Switch loaders; `portgen` template scripts are adapted from them (GPL-3.0, text in `templates/unity/game/licenses/`) |
| DroidPlay | enjoyerofslop (github.com/enjoyerofslop/droidplay-core) | Switch NVN → Vulkan |
| malisx2 | bmdhacks (github.com/bmdhacks/malisx2) | alternative libmali for the R36S |
| Aurora GLES | bmdhacks | reference for a GameCube/Wii recompilation |
| nxnative | seedds (github.com/seedds/nxnative) | native Switch reference |
| animalwell-port (x86-64 → GLES recompilation) | bbbreaddd ("bread") | lesson in `entries/static-recomp-pc-x86-64.md` |
| Bender Port Builder | author of the "Bender" package | studied by reading only (`entries/bender-port-builder.md`) |
| box86 / box64 | ptitSeb and contributors | x86 on ARM |
| Wine | Wine project | Windows games |
| Il2CppDumper | Perfare (MIT) | IL2CPP names and offsets |
| dxbc-spirv | doitsujin (Philip Rebohle) | D3D9 SM3 shaders |
| SPIRV-Cross, glslang | Khronos Group | SPIR-V → GLSL ES, validation |
| innoextract | Daniel Scharrer | GOG installers |
| SDL2/SDL3 | Sam Lantinga and contributors | window, input, audio |
| XBE Recomp; XenonRecomp/UnleashedRecomp; ReXGlue | TGP482; hedge-dev; ReXGlue authors | Xbox recompilation references cited by the guides |

Third-party guides summarized in `port-knowledge/ref/README.md` keep each author's credit there; the full texts are not in the kit.

Missing or wrong credit? Fix it here and in `tools/README.md`.
