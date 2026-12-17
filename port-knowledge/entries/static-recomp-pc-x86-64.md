# Windows x86-64 PC game with its own engine: static recompilation on the device (the Animal Well PortMaster model)

- **Scope observed:** PortMaster port of Animal Well by "bread" (`github.com/bbbreaddd/animalwell-port`, 7 commits,
  2026-11-30), built on NightSightProductions' **Recomp-Framework** (MIT, `d519b5a`; original target: Apple Silicon).
  Package read on 2026-12-01 (58 MB zip); not tested by us on a device.
- **When it fits:** an **x86-64 .exe with its own C/C++ engine** (no VM/JIT/script), few Win32 imports and a
  render layer of the game's own. Animal Well: 1 .exe with embedded assets, ~1750 functions, D3D12/D3D11, XAudio, XInput.
- **When it does NOT fit:** Unity Mono, .NET/XNA, GameMaker VM, Java, Lua: the game code is born in a JIT/VM, so recompiling
  the .exe does not help (use pmunity, FNA/Mono, gmloader, etc.). Unity IL2CPP and Unreal would be possible in theory, but
  `UnityPlayer.dll`/the Unreal engine = tens of MB, thousands of functions and hundreds of Win32/D3D APIs → out of scale.
- **Store and license checks:** replacing Steam/GOG client calls with "no store" stubs is acceptable only when the game has
  no license check (the stub just stops the game from hanging without the client). If the game validates ownership, a license
  or online activation, stop: do not bypass it.

## How it was done (reusable pieces)

1. **Per-function translation, on the console itself** (the generated binary is derived from the .exe and cannot be distributed; so
   the package carries the **kit**: `aw-translate` (Capstone x86-64 → C, one `F_<address>(CPU*)` function each), `aw-prepare`
   (shaders), `aw-compile` + a slim clang-17 and static libs). `first-launch.sh` runs once (~5 min, work in
   `/dev/shm`), checks `cache-id` (sha256 of the kit) and **deletes the tools** afterwards. It uses PortMaster's `patcher.txt`
   (progress screen via LÖVE) when available. The required .exe has a **fixed SHA-256** (Steam build 16245418).
2. **Fixed function list** (`ranges.txt`/`metadata.txt`): the bounds of each function were obtained off the console; the translator
   discovers nothing on its own.
3. **Identity image:** guest address = host address (PE mapped at base 0x140000000). Indirect calls
   through a table (`call_ind`: function aligned to 16 in .text → 1 load).
4. **x86 memory (TSO) on ARM:** acquire loads / release stores (LDAPR/STLR) on global memory; stack and read-only sections
   with plain access. Without this, the game's lock-free queues break. SSE becomes clang vectors (NEON).
5. **Replacement instead of OS emulation:** `game_functions.json` maps .exe addresses to native C:
   - CRT (memset/memmove/malloc/new, printf/format, TLS, threads) → libc;
   - platform (XInput/XAudio/saves/time) → **SDL2** (`game_platform.cpp`); the game's Vorbis → stb_vorbis;
   - **renderer:** the game's own render *wrapper* functions are swapped for calls to a **GLES 3.1** renderer
     (`game_renderer.cpp`, ~1400 lines). No D3D/Wine/vkd3d at run time.
   - hot functions **decompiled by hand** ("recovered": frame update, light, shadows, particles, vines, tiles).
6. **Shaders:** the game's DXBC → `vkd3d-shader` → SPIR-V → SPIRV-Cross → GLSL ES 3.10, **at preparation time**. On top, hand-recovered
   GLSL per family (bloom, composite, fluid, lighting, postprocess) and **3 "compact" handheld shaders** (543/576/585) with simplified
   lighting. GLES program binary cache.
7. **Handheld profile as a game option:** "Graphics Quality = Good" (default) uses the cheap path (fewer light/bloom/water
   passes; bloom removed from the scene renderer); "Best" = full render. Draw cropping, deferred clear,
   VBO ring, `AW_SWAP_INTERVAL`, `AW_PROFILE`, `AW_SCREENSHOT_FRAME` for measuring.
8. **Toolchain:** zig-bootstrap clang 20 on the host; small clang-17 + `ld.bfd` + static libc++ in the package;
   `min_glibc 2.28`, aarch64, depends only on `libGLESv2.so.2`, `libSDL2`, libc.

## Lessons for us

- The decisive difference from our Switch/box64 route for Animal Well (GPU ~48 ms/frame on the RG43H, ~60 passes):
  it **does not reproduce the original pipeline**; it rewrites the expensive passes and offers a reduced mode. The bottleneck is GPU, not CPU.
- The right cut point = the **game's render layer**, not the API (D3D12/NVN). Faithful API translation inherits the whole cost.
- Distributing the *translator + compiler* and generating on the device satisfies the "derived executable is not distributed" rule.
- High human cost: function map, CRT, platform and renderer are **per game**. Worth it for a small game with its own
  engine; not a generic tool.

## Measurement: GameMaker YYC (Berserk Boy GOG 1.0.6, 2026-12-01)

Read-only triage with `tools/recomp/pe_triage.py` (Capstone 5 on WSL, ~2 min):

- PE x86-64, `.text` 25 MB; **136,851 functions** by `.pdata` (23.9 MB of code, 5.7 M instructions). Animal Well: ~1750.
- Game code named in the .exe: ~9,000 `gml_*` names (2083 Object, 1565 Script, 796 GlobalScript, 4574 RoomCC);
  the rest is runner + CRT.
- 294 imports in 19 DLLs: D3D11 only `D3D11CreateDevice` (the rest via COM vtable), `xinput1_3.dll` by name,
  audio with no direct import (COM/`CoCreateInstance`), Media Foundation (intro video), WinINet, WS2_32, WINMM joy*,
  GDI+, dialogs. DLL extensions alongside: `video_player.dll`, `execute_shell_simple.dll`.
- ISA: AVX in 17 functions, SSE4.2 `pcmpistri` in 3, x87 in 182, 4 `cpuid` + 2 `xgetbv` → CRT dispatch pattern
  (memcpy/strlen); if confirmed, they disappear when the CRT is swapped for libc. 104 thousand indirect calls (`call_ind` table).
- Verdict: technically possible, but ~80x Animal Well. Compiling on the device (bread-style kit) is not viable on 2 GB/A53;
  it would only work compiled on the PC, for own use, without distributing. Human cost dominated by replacing the runner
  (D3D11 via COM, audio, input, video) without symbols. Not started.

## Measurement 2: game × runner boundary in Crypt Custodian (GOG 1.1, 2026-12-01)

`tools/recomp/yyc_scan.py`: links each `gml_*` string to the function (the YYC table stores `{name, function}`, function pointer
8 bytes after the name) and measures what that code calls outside itself.

- x86-64 .exe 36 MB, 69,620 functions, 26.2 MB of code. **7,656 `gml_*` functions = 19.5 MB = 74% of the code.**
- Direct calls leaving the game code: ~499 thousand, to **only 254 functions**: 107 also used by the
  runner (19 KB in total) and 147 used only by the game (YYC-generated helpers/templates, 18 KB, translatable together).
  90% of the calls land on 29 targets, 99% on 91.
- Indirect: 48,928, **all `call [reg+0x8]` or `[reg+0x10]`**: virtual methods of runner objects (hypothesis:
  `InternalGetYYVarRef`/`…L` of `CInstance`). None through a global pointer. Note: the MSVC vtable has 1 destructor slot
  and the Itanium one (Android/clang) has 2, so the indices change; fixable in the translator if confirmed.
- ISA: AVX in 18 functions, `pcmpistri` in 2, `cpuid`/`xgetbv` present → probably the CRT.
- Runner: `Runner\VC_Runner\...`; `data.win` bytecode 17, GEN8 2.0.0.0, chunks with PSEM/PSYS/FEAT/FEDS →
  GameMaker ~2023-2024 (exact version not pinned).
- **Implication (hypothesis to prove):** translating only the `gml_*` code + helpers and linking it to an ARM runner of the same
  version (the `libyoyo.so` used by gmloader-next) would have a small boundary: ~107 functions + 2 virtual methods.
  Graphics/sound/input/data.win would stay with gmloader. Risks: MSVC × clang layout of `RValue`/`CInstance`/`YYObjectBase`,
  Win64 × AAPCS64 calling convention (generated bridges), exact runner version. ARM runner:
  there is no `libyoyo.so` on the machine (2026-11-23); legitimate source = the runtime of the same version downloaded by the
  user's own GameMaker IDE (Android export), never a third-party APK.

## Measurement 3: official GameMaker 2026.1.1.30 runtime with the Android module (the user's LTS IDE, 2026-12-01)

Cache: `<ProgramData>/GameMakerStudio2-LTS2026/Cache/runtimes/runtime-<version>/`. The Android module is downloaded when
Android is chosen as the target in a project (the "Runtime Feeds" screen only lists versions). Scripts: `tools/recomp/`.

- `yyc/include/YYGML.h`, `YYRValue.h`…: official headers for the YYC boundary (RValue, YYVAR, `YYGMLFuncs`,
  `SLLVMVars`, `InitLLVM`). `CInstanceBase` = virtual destructor + `InternalGetYYVarRef` + `…L` → on MSVC +0x8/+0x10
  (matches Crypt Custodian's 48,928 indirect calls); on clang/Itanium +0x10/+0x18. **Hypothesis confirmed.**
- `yyc/android/arm64-v8a/lib/libyoyo.a` (28.7 MB, 1098 objects): static ARM64 YYC runner, defines `g_pLLVMVars`
  and expects `InitLLVM(SLLVMVars*)` from the game code → this is what the IDE links to the generated C++ in the Android YYC export.
  `yyc/android/Template/jni/Android.mk` shows the linking.
- `android/runner/.../arm64-v8a/libyoyo.so` (VM, the type used by gmloader-next): exports 25,044 symbols, the
  same 158 API functions from the headers as the `.a` and 2267 native `F_*` functions; it does not export `g_pLLVMVars`.
- **Proposed route:** translate the `gml_*` functions + helpers + tables (`SLLVMVars`, `YYGMLFuncs`, YYVARs) from the .exe,
  generate Win64→AAPCS64 bridges and fix vtable indices, link with the **same-version** `libyoyo.a` → a
  YYC Android `libyoyo.so` → gmloader-next (as in Well Dweller). All on the player's PC; we distribute only the tool.
- Pending: exact runner version of the game (the 2026 LTS IDE only lists 2026.x; the game is ~2023-2024) and RValue/YYObjectBase
  layout between MSVC and clang (check against the headers).

## Check before reusing

- Game engine (step 3 of AGENTS.md); 64-bit; few DLLs (`objdump -p`/imports); presence of anti-tamper/DRM
  (Steamworks with a check → stop). The exact .exe version must be pinned (hash).
- Recomp-Framework supports GP+MMX+SSE up to 4.1 and partial x87; no SSE4.2 string ops, AVX → check with Capstone.
- Source: `<ports>/animal-well/STATUS.md` (section "Third-party PortMaster port"), repositories cited above.
