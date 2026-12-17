# Switch game with NVIDIA OpenGL on the NextOS runtime: what to adapt

Measured on Aggelos (Clickteam, 2026-12-02, RG43H/Mali-G52 g29p1). Project: `<ports>/aggelos` (STATUS.md).
Game files, keys and firmware come only from the user's own console/cartridges, dumped by the user.

## Method

- SDK 22 may use ZBIC in NSO segments (flag 7). `tools/switch/swpkg.py` reads this format with the optional Python package `zbic`; check the hashes of each segment. Validated on Well Dweller's `main` (`welldweller/STATUS.md`).
- Reuse the adapter 20XX's `20XX_ArkOS/work/native` tree (GPL3) **unedited**; each change is a text replacement
  with an expected count in our own `build.py`. Generate `image_table.h`/contract/`xx_entries.h` from the NSO symbols
  (`xx_gles.h` looks for GL in `subsdk1` and for nnSdk in `subsdk0`: in Aggelos they are `subsdk0` and `sdk`).
- Test cycle: build on WSL (Zig, `-mcpu=cortex_a53` to serve RK3562 and RK3326), `scp` the binary, run with a time limit,
  kmsgrab capture, button injection through evdev. Each runtime stop (`STOP status=…`) says what is missing.

## Traps found (they apply to other titles)
| Symptom | Cause | Fix |
|---|---|---|
| `STOP UNIMPLEMENTED_IPC_COMMAND` | a service/command that 20XX did not use | own dispatch before the stop; log endpoint+command to identify it (e.g. `ICommonStateGetter` 60/61) |
| jump to `pc=0` after a GL call | the game's GLEW only loads functions of the advertised version/extensions; the game calls GL 4.x without checking | advertise GL 4.5 + ARB extensions covered by GLES 3.2; fill the `__glew*` pointers with trampolines that resolve on first use |
| fill-in disappears before the game uses it | **the rtld zeroes the modules' .bss (the rtld's memset via MOD0) after the loader** | fill on the first `eglGetProcAddress` |
| huge RSS right at boot (500 MB) | the same rtld memset touching the whole .bss | include the rtld memset in the lazy-zero trap and allow `main.data.seg` in the scope (`madvise`) |
| shader does not compile | desktop GLSL 450/150 with float×int comparison | `#version 300 es` + precisions; if it fails, comparison integers → float |
| upside-down image | `glClipControl(GL_UPPER_LEFT)` | `glClipControlEXT` (Mali G52 has it) + inverted V on the presentation quad |
| ~9 fps with idle CPU | `SendVibrationValue(0)` several times per frame, each waiting for the SDL thread | do not resend an equal value |
| per-draw cost grows within the frame (Mali) | the driver's per-render-pass list loop on every draw (quadratic) | `glFlush` every 16 draws: draws 10.8 → 5.2 ms/frame |
| content smaller than the screen | the Switch Clickteam runtime assumes 1280x720 | report 1280x720 and let the blit shrink |
| game closes on room/scene change (`STOP AUDREN_STOP_PENDING_WAVES_REQUIRED`) | stopped voice with wave buffers in the queue; the runtime only discards the queue with `ANIMAL_WELL_SHADERS` | discard the queue in the `#else` (like the Switch server); see Aggelos's `build.py` |

| Symptom | Cause | Fix |
|---|---|---|
| static title, HID registers the buttons, only the main thread spins reading the touch buffer | Well Dweller, SDK `fed212d6…`: the reader at `sdk+0x506ca8` rejects an odd version, but the producer used the sample number as the version | publish an odd version while writing and an even one when done, with memory barriers. Keep the sample number consecutive. RG43H confirmed up to the new-game intro (2026-12-04, `welldweller/STATUS.md`). |

### GameMaker YYC (Crypt Custodian, 2026-12-02: title on the RG43H in the 1st session)
The runner uses the GLES path: `opengl` only exports `egl*` and every `gl*` comes from `eglGetProcAddress` (no GLEW, no fake GL 4.5).
A function missing on the host → return **NULL** (GameMaker checks). Sources: `ports/crypt-custodian/src/{tools/build.py,cc/}`.

| Symptom | Cause | Fix |
|---|---|---|
| `STOP UNSUPPORTED_LAUNCH_PARAMETER_KIND detail=1` | `PopLaunchParameter(kind=1)` (user channel) | answer **0x480** (`NoDataInChannel`); 0x680 makes the SDK abort |
| `malloc(): invalid size (unsorted)` in the host | **bug in 20XX's shader normalizer**: moves `#extension` to the top without counting it in the `malloc` | buffer `ver_len + 2*pos + …` (SIGABRT with `backtrace()` + `addr2line` found `shim_glShaderSource`) |
| `STOP INVALID_ROMFS_READ_RANGE` (~320 MB) | `audiogroup1.dat` read in one go | read limit 64 MiB → 1 GiB |
| `STOP AUDOUT_PCM_RANGE` | `AudioOutBuffer.next` and `data_offset` with garbage (the server ignores them) | zero both before the check |
| `CPU_FAULT` in `sdk` right after `GetGraphicsMemoryInfo`/`DumpGraphicsMemoryInfo` | `nv::` queries the nonexistent NVIDIA driver; `Dump` is a 4-byte `b` + 12 of padding | hooks: `Get…` → memset 64 bytes (like the SDK without graphics); `Dump` → nothing |
| `GET_SERVICE irs` / `INVALID_SESSION_HANDLE` | IR camera: 304 must return a shared memory handle | own endpoint: `shared_create(0x8000, read)`, 311 returns a handle, the rest succeeds |
| others | `set` 9 (`GetKeyCodeMap2`), `hid` 128 | zeroed buffer; `hid` commands without output = success |
| **low fps (13 on title, 11 in game) with CPU to spare** | `SendVibrationValue(0)` several times per frame; each waits for one lap of the SDL thread (`hid_rumble_request`, 95% of the main thread's blocking in `perf record -e sched:sched_switch -g`) | a value equal to the last one applied answers immediately (`input_host.h`): **11 → 28.5 fps**. Applies to any Switch game that sends vibration every frame (Animal Well had `AW_RUMBLE_OFF`) |
| crackle, constant ~4% `underrun` | audout with only 2 buffers of 800 samples (33 ms); the buffer only returned to the game after being played | return the buffer once it has been copied into the host ring, up to 3200 samples ahead (`audout_queue.h`): underrun 0 |

Pacing diagnostic that worked: `/proc/<pid>/task/<tid>/schedstat` twice 5 s apart gives running / queued /
(rest) sleeping per thread. This separates "lack of CPU" from "waiting". Then `perf record -e sched:sched_switch -g -t <tid>`
filtered by `prev_state=S` shows where the thread sleeps. **Careful: this counts events, not time.** In Crypt Custodian,
after the vibration fix, half of the sleep *events* were on the runtime's global mutex, but measuring time (`CC_SVC_STATS`
in the port's build.py) the main thread waited on that mutex only 0.4%. The time was in the Mali `eglSwapBuffers`:

| Symptom | Cause | Fix |
|---|---|---|
| fps stuck (~29) without lack of CPU; `XX_PROF=1` shows high `swap` (13 ms/frame) | the swap (SDL kmsdrm + Mali gbm) waits for the GPU to finish the frame: CPU and GPU in series. Not vsync: fps changes continuously with resolution | render at the panel size, keeping `AGG_DISPLAY_*` at 1280x720: **29 → 37.5 fps** in the stage, title 60. In Crypt Custodian the calculation is automatic (`cc_render_from_panel` in build.py: the largest 16:9 that fits, up to 1280x720, optional `XX_RENDER_SCALE`); copy it to other 20XX ports instead of fixing `XX_RENDER_W/H` in the launcher |
| same symptom, GPU only ~50% busy (`/sys/class/devfreq/ff320000.gpu/load`); the main thread sleeps in `futex` inside libmali while `mali-cmar-backend` stays in `ppoll` | libmali's `eglSwapBuffers` waits for **all** the work submitted by the context, not just the window's. So deferring the swap on the same thread (swap N-1 at the start of swap N) changes nothing, and GPU on `performance` does not either | **present on a dedicated thread**: game context without a surface (`EGL_KHR_surfaceless_context`), game FBO with 2 alternating color textures, `glFenceSync` + `glFlush` on swap; a shared context on the other thread does `glWaitSync` + blit + `SDL_GL_SwapWindow` (enter via `SDL_GL_MakeCurrent`, otherwise SDL2 refuses the window). Crypt Custodian: **37.4 → 56 fps** in the stage (`src/cc/cc_present.h` + 3 anchors in build.py). Also applied to Aggelos (`src/agg/agg_present.h`, 4 anchors): fps did not change because the game caps itself at 30 fps by its own sleep, but the main thread's CPU dropped 6.5 → 0.9 ms/frame in swap/blit; it only gains fps where CPU is the bottleneck. When measuring, use the same launcher variables (`AGG_FLUSH_EVERY=16`), otherwise the baseline falsely comes out at 20 fps |
| **same symptom in a Unity APK (dtr-loader), no source** | 32 ms swap in a 96 ms frame (Death's Door, RG43H) | the thread can be made **with LD_PRELOAD only** (`deathsdoor/experiments/adapter/dtr-adapter.c`, `pt_init`/`pt_post`/`pt_main`): interpose `SDL_GL_SwapWindow`, `SDL_GL_MakeCurrent` and `glBindFramebuffer` (fb 0 → own FBO); GL functions through `SDL_GL_GetProcAddress` (`dlsym(RTLD_NEXT)` gives NULL because SDL opens libGLESv2 via dlopen) and EGL through `dlopen("libEGL.so.1", RTLD_NOLOAD)`. Correct image, swap 32 → 0.5 ms, **but fps 10.4 → ~11**: the time only moved. **Before implementing, measure whether the swap is the only wait** (probe `DTR_SWAP_PROF`: time in the swap and between swaps; then `perf sched_switch` of the render thread). If the rest of the frame is already waiting or driver CPU, the thread does not pay off. In Death's Door, `perf sched_switch -a` (with `-p` the thread's return is not recorded and the time vanishes) showed UnityGfx sleeping 43% in libmali's `sem_wait` with and without the thread, driver mutex ~0, and the presenter's swap waiting ~80 ms/frame: the GPU is the limit (independent of resolution), despite devfreq `load` at 26-55%. Script: `deathsdoor/scripts/ddsched.sh` + `offcpu.py` |

Tools: `XX_PROF=1` (ms/frame and swap every second); GPU load in `/sys/class/devfreq/ff320000.gpu/load`;
off-CPU perf with `--call-graph dwarf,8192 -p $(pidof …)` (`pgrep -f` caught the wrong process and `-t` produced no samples).
The global broadcast on every SVC (`kernel_changed`) wakes all waiters (thousands/s); removing the broadcast from SVC 0xb
reduced the wakeups but did not change fps.

gdb on the console is no use with this runtime (it uses `brk`/SIGTRAP; forwarding the signal kills the process).

## Useful diagnostics
- `perf record -t <pid>` on the main thread: the code `.seg`s are mapped from the file, so perf shows `main.text.seg+off`.
- Count of the main thread's waits (`SleepThread`/`WaitSynchronization`) separates "game sleeping on purpose" from "lack of CPU".

## Fitting in ~900 MB (R36S): Crypt Custodian, 2026-12-02
- **Large RomFS reads become anonymous RAM** (GameMaker reads whole `audiogroup*.dat`/data in one `pread`). Align large files to 4 KiB
  when mounting the RomFS and map the file (`mmap MAP_PRIVATE|MAP_FIXED`) over the aligned middle of the buffer: clean,
  reclaimable pages. Crypt Custodian: ~490 MB stopped being anonymous (patch `CC_ROMFS_MMAP` in `ports/crypt-custodian/src/tools/build.py`).
  Without alignment in the RomFS, an aligned destination is not enough (offsets …1d0).
- **GPU texture does not show in VmRSS**: look at MemAvailable. With rendering at 640x360, halving pages ≥ 1024² on upload
  (`CC_TEX_HALF`, including `glTexSubImage2D` on them) costs no visible sharpness and freed ~380 MB.
- **Transient RAM peak inside Mali with few GL objects** (Aggelos on the R36S, 12-02): updating a large atlas still used by pending draws with `glTexSubImage2D`
  makes the driver copy the whole texture (copy-on-write); dozens per frame = hundreds of MB and OOM.
  Measure with `sudo cat /sys/kernel/debug/mali0/gpu_memory` (4 KiB pages) × the sum of GL objects. Fix: `glFinish` before
  `TexSubImage` on a large texture if there was a draw since the last sync (`AGG_TEXSUB_SYNC`, `ports/aggelos/src/agg/aggelos_glmem.h`): 400 → ~95 MB.
- Capture via `glReadPixels` (`XX_CAPTURE`) may omit the letterbox bands; confirm the aspect ratio on screen.

## Performance on the A53: perf -g and skipping Draw (Crypt Custodian, 2026-12-02)
- The guest (NSO) code keeps the frame pointer: `perf record -g` unwinds up to `_start`; aggregate the inclusive time by return address with `perf script -F ip` to find Step × Draw without symbols.
- GameMaker 2024.4 runs 1 step per frame: skipping the room draw on alternate frames (diverting the `bl` through a trampoline in its own page within 128 MB; the slack at the end of `.text` is used by the TLS stubs) took the R36S from ~33 to ~47 steps/s. Details: `<ports>/crypt-custodian/experiments/2026-12-02-r36s-drawskip.md`.

## Performance patch in guest code (prfm in a linked-list loop): Aggelos, 2026-12-02

- Place for the trampoline: the **zeroed slack of the last page of the NSO's `.text`** (between `file_size` and `map_size`), within reach of `b`.
  The runtime's TLS stubs use the **start** of that slack and are installed before the hooks: use the **end** and check that it is zeroed.
  Install after `xx_install_hooks` (mprotect RW → write → `__builtin___clear_cache` → RX), checking the original opcodes.
- Use only registers proven dead on every path after the point (read the branch targets); a scaled register `ldr`
  only accepts `lsl #3` for 64 bits (16 B object: separate `lsl`).
- In a chain loop (`next = list[obj+N]`) on the in-order A53: the gain comes from **overlapping** the misses (the next object's lines
  in flight while the current one is tested); r17 does not drop (prefetch counts as refill). Aggelos: −12% work per frame.
- **Measurement:** a game that sleeps to pin its pace quantizes fps (Aggelos: multiples of 16.7 ms → fixed 20.0); and memory layout
  can change between runs (same room: 49 or 57 ms/frame). Compare **work per frame** ((time − sleep)/frames, with
  `AGG_WAIT_STATS`) and cycles/frame in the **same layout**, with repetition; fps alone misleads. Details: `<ports>/aggelos/experiments/2026-12-02-floresta-objetos.md`.

- Keep the 1280×720 logical resolution in Well Dweller. Reporting 640×480 to the game on the R36S triggered IPC 0x7e5; the original logical resolution allowed rendering at 640×360 on the 640×480 panel and reaching the language selection (2026-12-04, `welldweller/STATUS.md`).
- **Low FPS with samples in the SDK's Npad reader:** check whether it repeats the read when it finds an odd version (Well Dweller v196608, `sdk+0x4fcec4`). Publish an odd version before writing and an even one when done. Keep the sample's consecutive number in the payload and publish the tail after writing. On the R36S, the loop dropped from 181/1,400 to 0/1,113 main-thread samples. Confirm the protocol in each game's SDK. [Well Dweller experiment](../../../ports/welldweller/experiments/2026-12-04-r36s-fps.md).
- **Really lowering the resolution = dock mode** (Absolum 2026-12-08; Aggelos under test): in handheld mode many games fix 1280x720 and ignore
  `GetDefaultDisplayResolution`; in dock mode they read it. In Aggelos's NextOS runtime: `AGG_OPMODE=1` (ICommonStateGetter 5/6 = dock/Boost)
  + `AGG_DISPLAY_W/H` + `XX_RENDER_W/H`, and `XX_RT_NOSCALE=1` if the game already draws at the reported resolution (otherwise the shim shrinks again).
  Check the log to see whether the game calls command 5 (`AGG_OPMODE command=5`). In DroidPlay the equivalent is `DM_OPMODE=1` + `DM_DISPLAY_W/H`.
