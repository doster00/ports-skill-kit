---
name: ports
description: Create port projects and diagnose Android, PC, Switch or emulated games on Linux ARM handhelds (R36S, RG43H, RG43V, RG52 Mini and similar). Use for loaders, graphics compatibility, memory and game performance. For firmware, use darkos-aislpc.
---

# Linux ARM ports

**Knowledge base root: `<kit>`** (`install.py` writes the kit path here). Every relative path in this skill starts there, not at the current folder
or at the skill folder (the skill is installed globally and works from any project). General rules and recipes:
`<kit>/AGENTS.md`. Credits: `<kit>/CREDITS.md`.

Solve the current phase with reproducible evidence, keeping the user's game intact.

## Cycle

1. **Does it exist already?** Look the game up in `port-knowledge/PORTS.md` and, if time allows, a third-party port
   (PortMaster, NextOS). A finished third-party port ends or changes our route; study it by reading only and credit it.
2. **Project.** New: `port-template/new-port.py <destination>`. Existing: keep its structure and read `STATUS.md`
   (template in `tools/handheld/STATUS.template.md`). Write down backend, data origin, device, firmware and an observable goal.
   Known symptom: `port-knowledge/INDEX.md` first.
3. **Licensing gate.** The game must come from the user, as an original, unmodified copy. PairIP, a modified/repacked/"patched"
   APK, a subscription or account gate, Play Integrity, DRM or online activation **stop the route**: explain and ask for an
   unprotected build from the publisher (`entries/protection-and-licensing.md`). `apkport` and `portgen` block these cases.
4. **Route** (`port-knowledge/ROUTES.md`), in short:
   - APK: `<kit>/apkport/AGENTS.md`; **always** run `analyze` and `plan` before choosing a tool, with the whole `.xapk`/`.apks`
     (the base APK alone lacks the `.so` files and reports "java-only"). The Unity route depends on the ABI: `armeabi-v7a`
     only → pmunity (`ua_host` armv7); with `arm64-v8a` → portgen (`unity6-gles3`/`dtr-loader`), pmunity as fallback.
     `blocked`: show blockers/alternatives and stop that route; never `--force` it.
   - PC Unity: pmunity (`port check` → donor → `port new`); pitfalls in `entries/unity-pmunity-pitfalls.md`.
   - Switch (a dump of the user's own console and cartridge): `tools/switch/swpkg.py` (build-id, bss, services, imports).
     OpenGL → NextOS/20XX runtime; NVN → T2 loader (NVN→GLES, preferred on R36S) or DroidPlay (NVN→Vulkan). Before translating
     shaders, look for the embedded source in the `.NVN` (`tools/switch/nvn_extract_src.py`). Entry: `entries/switch-nso-native.md`.
   - Native PC without a box64/Wine route: `tools/recomp/pe_triage.py` and `entries/static-recomp-pc-x86-64.md` before promising anything.
   - GameMaker: `data.win` without CODE = YYC → gmloader not viable (`tools/recomp/yyc_scan.py`).
5. **Before adapting a backend**, check architecture, glibc symbols, graphics API and the features actually supported.
   A Vulkan version number does not prove each feature. Do not advertise missing features or return fake success from stubs.
6. **Loader, one phase at a time:** relocations → constructors → JNI_OnLoad → creation → first frame → audio → input → saves.
7. **One variable per experiment.** Keep a working reference (`.orig`/`.before-*`), identify the binary by hash/build-id
   and check the copy that actually runs. Never replace a `.so` while the game is running.
8. **Close the phase:** state with evidence, limitations and next test. A lesson useful for another port goes to
   `port-knowledge/entries/` + `INDEX.md` in the same session. For APKs, finish the `todo` items, validate, then package;
   other backends need equivalent validation (layout, licenses, no game data; `entries/delivery-package-checklist.md`).

## Lessons that change decisions

- **Image only from a capture or from the user.** 60 fps, audio and `eglSwapBuffers` do not prove an image: fixed-function GL
  gave a black screen at 60 fps (`entries/switch-gl-fixed-function.md`). Convert raw captures with `tools/device/raw2png.py`.
- **SSH test ≠ game launched from the menu.** EmulationStation takes 100–230 MB; at 1 GB the game may only fit if the launcher
  closes ES and restarts it on exit (`entries/launcher-closes-es.md`). Measure RAM with the game launched the user's way.
- **GPU memory does not show as anon.** On Mali it appears as `file-rss`; each RenderTexture costs ~173 KB of driver malloc.
  Measure with `gpu_memory`/`mem_profile` and `tools/gpu/vkmemlog/` before blaming the game heap (`entries/memory-1gb.md`).
- **The R36S heats up.** It passes 80 °C in ~2 min with a full GPU and the clock guard drops to 400 MHz; compare in the same
  thermal state and log the temperature (`entries/gpu-per-draw-game-shaders.md`, `entries/find-the-ceiling-and-measure.md`).
- **GPU cost sits in a few draws.** Global options (mediump, RGB565, invalidate) usually change nothing; measure per draw and
  lighten the game's heavy shader. A reduced internal render resolution was the largest single gain seen.
- **Unity stutter:** measure frame by frame (`UA_FRAME_LOG` + `tools/device/framesum.py`) before blaming the JIT; the sampler
  overstates the JIT during global GC pauses (`entries/jitwarm-probe-cctor-mono6.md`).
- **Third-party ports may change the system** (zram, swappiness, volume, killing pm_finish): read the launcher before running it
  (`entries/bender-port-builder.md`). Ideas taken from them are credited in `STATUS.md` and in the entry.
- **Panel orientation in every port:** RG52 = portrait 720x1280. Static SDL3, custom EGL/GBM/DRM and custom Vulkan front ends
  do not rotate: the launcher must detect portrait and apply the route's rotation. Mandatory item in
  `entries/delivery-package-checklist.md`; details in `entries/rg52mini-sdl3-kmsdrm-rotation.md`.
- **Heat on the RK3562 too:** GPU falling 900→300 MHz with `min=max` changing by itself is the `power_allocator` (75 °C trip),
  not a daemon. A CPU cap in the launcher (`scaling_max_freq`, restored in `trap EXIT`) gives budget back to the GPU
  (`entries/cpu-cap-thermal-budget.md`).
- **Unity APK on dtr-loader renders full screen:** `Screen.SetResolution` is ignored; if `DTR_RES` does not change fps, check
  the real viewport and use a render scale (`entries/apk-unity-render-scale.md`).
- **dtr-loader, services and extra libs:** no sound with FMOD → `libOpenSLES.so` module and FMOD constructors
  (`entries/dtr-fmod-init.md`); an extra lib (Wwise) with SIGSEGV at 0 → `load_sles()`/`load_aasset()` before `DTR_LOAD_LIBS`
  (`entries/dtr-native-lib-opensl-aasset.md`). Optional middleware (analytics, crash reporters, ads) may be stubbed with
  `DTR_NOOP=Class::method:n=V`; never code that decides license, account, subscription or purchases.
- **Unity 6 "Overflow in memory allocator"** right after a null String field from the fake JNI: give values to the new
  `android/os/Build` fields (`entries/fakejni-null-string-overflow.md`).
- **Switch SDK 19 (Unity 2022) on T2:** stops in order (audren REV15, `hwopus`, MSAA…) in `entries/t2-nvn-sdk19-unity2022.md`;
  NVIDIA OpenGL on the NextOS runtime in `entries/switch-opengl-runtime-nextos.md`.
- **Select+Start dead:** duplicated `guide` in the mapping or gptokeyb2 missing; `tools/device/exitwatch.py <folder> <process>` reads evdev.
- **Windows:** a `.sh` written by Python on Windows gets CRLF and breaks on the device; use `newline="\n"` (`entries/windows-wsl-pitfalls.md`).

## References on demand

- Catalog: `port-knowledge/PORTS.md`. Engine → route: `port-knowledge/ROUTES.md`. Devices: `port-knowledge/DEVICES.md`.
  Remote testing (stopping ES, capture, volume, input injection): `port-knowledge/DEVICE-TESTING.md`.
- Ready-made tools (ours and third-party, with credits): `tools/README.md`; summary in `entries/tools.md`.
- Performance: [performance.md](references/performance.md) — measure before changing.
- APK: `<kit>/apkport/AGENTS.md` and `python -m apkport routes --json`.

## Invariants

- Only games, APKs and data the user legitimately owns and supplies, as original unmodified copies; never download a game and
  never distribute any of its content (including assets bundled in third-party zips).
- Never work around DRM, licensing, subscription/account gates, integrity checks or online activation; respect the blockers of
  the plan. Modified or repacked copies are refused, not "warned about".
- Profiles are defaults; device logs are evidence. Without a device: say "not tested". A live process does not prove an image.
- A generic ArkOS distribution requires glibc ≤ 2.30; a build that works on a recent dArkOS does not prove that compatibility.
- An exFAT card keeps neither executable bits nor symlinks; the launcher runs chmod and the port's links live in `/tmp`.
  A swap file on exFAT froze the R36S.
- Do not promise a tweak the backend does not implement, nor call a CPU reduction a gain without checking frames and visuals.
- Third-party code: respect its license (GPL-3.0 for NextOS, GPL-2.0 for gmloader) and credit the author in every package that reuses it.
