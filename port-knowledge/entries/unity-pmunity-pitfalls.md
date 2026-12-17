# PC Unity through pmunity: proven pitfalls and fixes

Scope: pmunity (wild1walker/portmaster-unity) android armv7 Mono route, GOG/Steam games, RK3562 and RK3326, Nov 2026.
Source: ports `moonlighter`, `undermine`, `haiku`, `childrenofmorta-gog`, `graveyard-keeper`, `monster-sanctuary`,
`skul-linux`, `enterthegungeon` (each has an ESTADO/AGENTS file with the details).

Store and license note: replacing Steam/GOG client calls with a "no store" platform or stub is acceptable only when the game has
no license check, i.e. the stub just stops the game from hanging without the client. If the game validates ownership, a license
or online activation, stop: do not bypass it.

## Assembly
- `unzip` skipped subfolders of the GOG installer → extract with Python (zipfile). Inno: `innoextract`.
- The pmunity clone on `D:` has CRLF and looks "all modified" on WSL: use the WSL clone `~/gk/portmaster-unity`.
- `pmu` needs `PMU_TPK=<venv>/site-packages/UnityPy/resources/lzma.tpk`, otherwise no bundle opens.
- The donor fails with a `~/.android/debug.keystore` created by a new JDK: rename it, Gradle generates another.
- Since Nov 2026 `python -m pmunity` does not exist: use the host `pmu` `~/gk/target-pmu-host/release/pmu` with
  `PMUNITY_REPO=~/gk/portmaster-unity` (`tools/port/out/pmu/pmu` is the console's aarch64). Model: `raiderkid/scripts/package.sh`.
- Unity 6 donor on Windows: upstream `tools/donor/Assets` unchanged and without its own manifest worked (6000.0.67f1, ~10 min;
  `raiderkid/donors/receita/LEIA.md`).
- `innoextract` with "zlib error: iostream error" midway (and `-t` fails the same): the `-1.bin` was still being downloaded
  (`certutil -hashfile` says "file in use"). Wait for the download to finish; it is not an innoextract 1.9 bug (Battle Chasers, 2026-12-06).
- A path with parentheses (GOG installers) breaks inline `wsl.exe -- cmd`: use a `.sh` script with `cd "..."` and `setup_*.exe`.
- Version ranges of pmunity 0962e170 (Dec 2026): converter only **5.6-6000.6**; arm64 players (mono-arm64, il2cpp-arm64) only
  **2017.4+**; Unity ≤2017.3 with Mono 2.6 (.NET 3.5) has no arm64 route; the android armv7 route **left upstream** (tag
  `last-armhf`). Unity < 5.6 Windows-only = no route (Battle Chasers 5.5.3p1, `ports/battlechasers/experiments/port-check-gog-pc.txt`).
- Unity CDN: on 2026-12-12 a full GET of the 2022.3.0f1 installers returned 0 bytes; 16 MiB ranges returned HTTP 206. The script `<ports>/bo-teal-lotus/scripts/download-unity.py` checks Content-Range and size per range. `scripts/build-donor.ps1` validates the Authenticode signature before installing.
- Unity 2022.3.0f1, Gradle 7.2 / AGP 7.1.2: D8 gave an NPE with `android-36/android.jar`; the editor's internal check also refused an SDK with build-tools only 30.0.2. The Gradle project exported by Unity itself compiled with compile/target API 30, build-tools 36, official AAPT2 7.1.2-7984345 and exclusion of the local donor's lint tasks. Script and logs in `<ports>/bo-teal-lotus/scripts/finish-donor.ps1` and the port's `experiments/`.
- Running a `pmu` downloaded from a third-party release was blocked by the permission system: build locally.
- armv7 route (APK with only `armeabi-v7a` or Mono armv7) without touching the main clone: `git worktree add --detach ~/gk/pmu-armhf last-armhf`,
  `cargo build --release -p pmu` with `CARGO_TARGET_DIR=~/gk/target-pmu-lastarmhf` (~3 min) and `PMUNITY_REPO=~/gk/pmu-armhf`
  (without it: "no portmaster-unity checkout"). On that tag `python -m pmunity` no longer exists. Ready scripts:
  `<ports>/appleknight2/scripts/{pmu-build,pmu-check,pmu-regen}.sh` (Apple Knight 2, 2026-12-08).

## On screen / in game
| Symptom | Cause | Fix |
|---|---|---|
| HUD cut off / image out of bounds | the game writes 1920x1080 to prefs/options on first run | write prefs/`options.ini` with the panel size in a `post_install` hook (Moonlighter, Graveyard Keeper) |
| Hangs on loading | Steam/GOG absent (`SteamUtils.GetServerRealTime`, fixed GOG platform → DllNotFound every frame) | Cecil patch: check/neutralize the call or switch the platform to "no store" (`umpatch.py`, `compatch`), only for games with no license check (see the note at the top) |
| Black title until Start is pressed (URP 2D) | camera without HDR draws into an FBO without color | `Camera.allowHDR = true` (`skul-linux`, `UA_GL_TRACE` showed it) |
| Half mirrored/transparent | D3D inversion (`UNITY_UV_STARTS_AT_TOP`) in a shader that reads the screen copy; pmu only fixes it in URP | swap the lines in the converted GLES3 (`haiku/grabfix`) |
| Magenta floor | `StructuredBuffer` in a D3D11 pixel shader not converted | pmunity SSBO GLES 3.10 patch + `UA_SDK_INT=22` (`childrenofmorta-gog/pmunity-ssbo-frag.patch`) |
| No sound (FMOD) | pmunity's FMOD player only reads 1.10 banks | the game's version of the FMOD Android armeabi-v7a libs in `lib/` via `post_install` (do not redistribute) |
| Start opens and closes the pause | ua_host sends Start = button 10 + Return | change `UA_PAD_NAME`; `UA_KEYMAP=start:escape` put the game in keyboard+mouse mode (reverted) |
| Dodge/LB does not work with 2 analog sticks | the launcher forces d-pad=analog | zero `UA_DPAD_STICK/UA_DPAD_SWAP` when `ANALOG_STICKS>=2` or RG52 |
| Very slow loading | per-component reflection (Children of Morta RMCCache: 64 s) | static cache via Cecil patch (64→22 s); `UA_GC_HEAP=256MB` |
| GPU at the limit | high resolution | `UA_RENDER_SIZE` (960x540 on the RG52) and the game's low options; check for cropping on the panel |
| `UA_RENDER_SIZE` has almost no effect; log `Hardware resolution scaling not supported, falling back to software scaling (blit)` | the game's resolution option wrote `Screenmanager Resolution` into PlayerPrefs and Unity draws at it | delete the keys; neutralize the resolution buttons via Cecil (Infinitevania: the player chose 4K and the screen came out giant) |
| small image in the lower-left corner when switching consoles (Tails of Iron, R36S→RG43H) | the game's own settings save kept the other device's resolution (640x480) and Unity draws at it inside the larger window | the launcher rewrites the resolution with `DISPLAY_WIDTH/HEIGHT` before opening; script in `ports/tailsofiron/launcher-patch.py` ("Saved resolution" block) |
| analog stick only moves one way on one console and works on another (Tails of Iron: R36S ok, RG43H left only) | armv7 native stub scaling the evdev axis with a 32-bit `long`: `(v-min)*65535` overflows with a ±32767 range (RG43H), not with ±1800 (R36S) | do axis math in `long long`; log the delivered state (`TI_XINPUT_LOG` in `ports/tailsofiron/xinputstub/xinputstub.c`) |
| Cursor on screen and "controller not identified" with `UA_POINTER=1` | pointer mode takes lstick/d-pad/A/B | `UA_POINTER_MOVE=none UA_POINTER_BUTTONS=none UA_POINTER_CURSOR=0` (keeps `Mouse.current` non-null) |
| Phone APK stuck on a touch screen (slider/OK; the pad reaches Unity but the UI ignores it) | touch-only UI | `UA_POINTER=1`; to avoid stealing the game's A/B: `UA_POINTER_MOVE=rstick UA_POINTER_BUTTONS=l2:left`; test with `UA_INPUT_SCRIPT="28:ptr=0.25/0.488 30:a~5 31:ptr=0.45/0.488 ..."` (Apple Knight 2, 2026-12-08) |
| Setup stops at "packing the game for the player" with `pmu: error: read_str out of bounds` (or `read_num`); `port check` warns "globalgamemanagers: not read (no class database…)" | Unity patch version newer than UnityPy's class database (`lzma.tpk`, embedded in pmu): PlayerSettings without a type tree changed layout. Okko 6000.3.26f1: the tpk only has 6000.3 up to 6000.3.11f1 and the object has 3 ints, 1 string and 1 int more than the 6000.3.0f1 tree | Find the object: UnityPy `read_typetree` per object of `globalgamemanagers`; find the fields: walk it with neighboring trees showing position/value (`ports/okko/scripts/ps-walk.py`, `ps-insert.py`); generate a tpk with the new entry (`ports/okko/scripts/tpk_ps6000326.py`, uncompressed) and export `PMU_TPK` in a `pre_convert` hook (pmu prefers `$PMU_TPK` to the embedded one). Reproducing on the PC with the native pmu takes seconds (2026-12-15) |
| Unity 6000.5+ (APK) without sound: `FMOD failed to initialize the output device (60)`, no OpenSL line | new HAL `PlatformAudio::AAudioPlugin`: output through AAudio (`dlopen libaaudio.so`), denied in `so_loader.c` (`g_denied_prefix`) | a `libaaudio` shim is missing in the runtime (callback → SDL audio); check with the strings `fmod_output_aaudio`/`AAudioPlugin` in libunity (Apple Knight 2) |
| Unity 2021 IL2CPP (APK) on the **dtr-loader** without sound: `FMOD failed to initialize the output device ... (19) Error loading file` | FMOD embedded in libunity does `dlopen("libOpenSLES.so")` and the loader returns a handle without `slCreateEngine` (see with `DTR_VERBOSE=1`: `dlsym(slCreateEngine) -> NULL`); forcing `low_latency=false` does NOT change the output | provide OpenSL ES→SDL: `ports/graveyard-keeper/portmaster-unity/runtime/android/opensles.c` (pmunity, MIT) (Stranger Things 1984, 2026-12-15) |
| Stuck at "Press any button" | PlayerInput actions with bindings only for `<DualShockGamepad>`/`<XInputController>`/`<SwitchProControllerHID>`; ua_host's pad is a generic Gamepad (it only becomes XInput with vendor 0x045E) | Cecil: `Gamepad.current` A/B/X/Y/Start in the screen's `Update` (Infinitevania `patch/ivpatch`) |
| Frame with expensive empty passes | a forgotten duplicate camera (no tag, Cinemachine off) renders before the main one and pays for post-processing | `UA_GL_TRACE` shows the block with `draws 0` + bloom; UnityPy lists cameras/tags per scene; Cecil disables the component in the player's `sceneLoaded`/Start (Infinitevania: 39 → 20 passes, ~10 ms of GPU) |
| Periodic hitches | `FindObjectsOfType(All)` in `Update` with an interval (subtitles 0.5 s, lights 1 s) | `UA_PROF` + `pmu-dev profsum --callers FindObjectsOfType`; Cecil skips/spaces out the scan |
| 30 fps with stutter and spare CPU/GPU | Unity Android paces by clock without Choreographer; SDL KMSDRM ignores swap interval 2 | [vsyncpace](unity-30fps-cadence-kmsdrm.md) |

## Memory
- PC RGBA textures: the `textures` step (ASTC) is mandatory at 1 GB. Measure RSS in the log (`[fps] ... rss`).
- A game that keeps the whole world loaded (Graveyard Keeper ~1.4 GB) does not fit in 1 GB without surgery.

## Hitching during play: measure every frame (Olija, R36S, 2026-12-07)
- Unity before 2021.1 on the Android player **follows `vSyncCount`**; a game that forces `vSyncCount=1` every frame
  (Olija: `MLoader.Update`) ignores `UA_FRAME_RATE=<n>` (ua_host only wraps `targetFrameRate`). To cap at 30:
  a Cecil patch that swaps `set_vSyncCount` for a method that sets `vSyncCount 0` + `targetFrameRate N`, read from the environment
  **at run time** (compare without rebuilding). Example: item (i) of `<ports>/olija/patch/olija-input.cs` (`OLIJA_FPS`).
  First, check whether the game moves by `Time.deltaTime` (otherwise 30 fps = slow motion): `scripts/dtrefs.sh` there.
- `UA_FRAME_LOG=/tmp/x.txt` (ua_host from the local clone `~/gk/portmaster-unity`, `runtime/host/frames.c`, uncommitted):
  time of each frame + GC counter, and every 50 ms majflt/pswpin/temperature/CPU/GPU/DDR. Summary:
  `python <ports>/olija/scripts/framesum.py x.txt <from_s> <to_s> <target_ms>` (histogram, frame-to-frame
  variation, slow frames tagged GC/swap/page). In /tmp (tmpfs), never on the card. The R36S kernel has no
  `/proc/self/io`: file reads only show up as page faults.
- Olija lesson: the "hitching" was not GC (zero collections in the stage and in scene changes; GCs are in the initial load);
  it was zram swap-in + thermal throttling (~80 °C). Measure before blaming GC.
- Construct game converted to Unity (C2U: `MRuntime`, `MLoader`, event sheets as data): the engine passes `deltaTime`,
  but the game runs proportionally slow when fps drops (Olija at ~28 fps "feels like 0.5x"). Idea under test: run
  `MRuntime.tick` (logic only) k times per drawn frame with `deltaTime/k`: item (j) of
  `<ports>/olija/patch/olija-input.cs` (`OLIJA_LOGICHZ`). Not validated yet (2026-12-07).

## Windows PC build with controller plugins, video in a bundle and heavy URP (Tails of Iron, R36S, 2026-12-08)
- `DllNotFoundException: XInputInterface` / `hid.dll` at boot (XInputDotNetPure, HidLibrary): our armv7 stubs with the
  same name (`lib<name>.so` in `lib/`). XInput reads evdev and returns the Xbox state; hid/setupapi say "no device".
  Ready source: `<ports>/tailsofiron/xinputstub/` (build with NDK r23b, `-Wl,--hash-style=both`; `-nostdlib` does not load).
- Bundles in `AssetBundles/<platform>`: the Android player looks for `Android/Android`; rename `WindowsPlayer` in the hook.
- Video (VideoClip) inside an LZ4 bundle: the Android player only plays from an **uncompressed** bundle ("could not translate
  archive"); the screen waiting for the video hangs forever. `tools/bundleunpack.py` (stdlib only) rewrites the bundle uncompressed.
- The PC build loads the URP assets of all platforms and uses the Windows one. Comparing `Windows*` with `NintendoSwitch*`
  in `globalgamemanagers.assets` shows what the studio cut for console (here: 2D light at 0.15). `tools/urptweak.py`
  swaps light/LUT/render scale inside the APK without changing sizes and fixes the CRC: 13 → 19 fps on the Mali-G31.
- `setup/patchscript` **moves and deletes** `*_Data` when it finishes: to redo the setup, resend the data.
- Large game in 1 GB: `lowmem_scale = 0.5` + `lowmem_block = [6, 6]` (4.6 GB → 432 MB) and extra zram per session with
  restoration in the launcher (`<ports>/tailsofiron/launcher-patch.py`).

## A scene that stops progressing with the process alive (Tails of Iron, RG43H, 2026-12-10)

- With the door and pause unresponsive, live collection showed 8,554 `SteamUserStats.SetStat` exceptions coming out of `ReportStatNode.Update`, before the scene update completed.
- Patch in `<ports>/tailsofiron/cecilpatch/offline-stats/`, applied to the APK with `cecilpatch/apkreplace.py`. It turns off sending statistics to the external service and lets the caller write the local counters. The user confirmed it worked. The retest log had zero occurrences of that error.

## R36S: Unity game limited by CPU and heat (Tails of Iron, 2026-12-08)

- Before touching scale/GPU, look at `cat /sys/class/misc/mali0/device/utilisation` and `top -H -o %CPU` during gameplay:
  in Tails of Iron the GPU was at 30-40% and UnityMain at 83% → scale 0.75 → 0.6 changed nothing.
- The R36S has a kernel passive trip at **70 °C** (`thermal_zone0/trip_point_0_temp`); a heavy Unity game runs at 75-83 °C and the CPU
  stays at 1008 MHz (`cpufreq/stats/time_in_state`). Raising the CPU to 1296 MHz gave no extra fps, only heat.
- `port_clocks.py` (copy from Infernax, also in olija/unmetal/gunbrella/torchlight2-nx): on the R36S the frequency list has 1368 MHz
  and the condition `top_khz <= 1296000` fails → it never raises the CPU; and the resume after the thermal guard does not give the CPU back. In practice it is the
  cooler behavior; do not "fix" without measuring a gain.
- Irregular pacing (50/67 ms frames, looks like frameskip): `export UA_FRAME_RATE=15` gives a constant 66 ms. In the `port.env` generated by
  pmunity the variable needs `export` (the launcher only does `source`). Profile: `UA_PROF=500` + `touch prof.req`; libunity names
  come from `nm -C` on `<editor>/PlaybackEngines/AndroidPlayer/Variations/mono/Release/Symbols/armeabi-v7a/libunity.sym.so`.
- Before "optimizing" a game like this, run a control session: in Tails of Iron the same stretch gave 18.5 or 22 fps depending on the
  game state, and a false +20% gain appeared when turning Animators off. `UA_DUMP_ANIM_OFF` and the letterbox camera
  (`UA_ASPECT`) changed nothing. UnityMain profile per area: script `sum3.py`/`sum5.py` described in `ports/tailsofiron/STATUS.md`.

## armhf route (tag `last-armhf`): `setup/pmu` must also be from that era (2026-12-08, Apple Knight 2)
- An aarch64 `pmu` built after the armhf removal (`~/gk/pmu-main`, 12-01) refuses in setup: `--target armhf: auto or arm64 (armhf was removed)`.
  Use the one from `~/gk/portmaster-unity/tools/port/out/pmu/pmu` (11-28) or build the tag's; `pmu port package` builds that arm64 pmu in
  emulated Docker and takes >20 min on a 4-CPU WSL. To test before the zip: port folder + `ua_host` (`runtime/build.sh`) + `setup/pmu`.
- The tag's `runtime/build.sh` requires `git submodule update --init runtime/thirdparty/libhybris` in a new worktree.

**Okko (2026-12-15), two extra traps:**
- mono64 route (il2cpp arm64 player + aarch64 Mono): the Android FMOD must be `arm64-v8a`, not `armeabi-v7a`.
  Hooks copied from armv7 ports (Infinitevania) must choose the ABI; see `<ports>/okko/scripts/post_install.sh`.
- Copying the rehearsal result (`tools/port/rehearse.sh`) to the card with `tar | ssh` fails on exFAT because of hardlinks
  (banks in `assets/` ↔ `Game_Data/StreamingAssets/`): copy those files separately (`okko/scripts/fixlinks.sh`).
  The rehearsal files belong to root: delete the folder through Docker (`okko/scripts/clean-rehearse.sh`).
- Image stuck at the bottom with a black band on top (Okko, 4:3): the PC game calls a 16:9 `Screen.SetResolution` from its
  own video options. `UA_ASPECT=16:9` in the port.toml `[runtime]` centers it with bars (60 fps kept).
  Find the call with `ilspycmd -t <Class>` (on WSL it needs `DOTNET_ROOT=$HOME/.dotnet`).
