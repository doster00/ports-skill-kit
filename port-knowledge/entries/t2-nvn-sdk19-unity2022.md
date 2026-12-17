# T2 NVN→GLES on Unity 2022 / SDK 19 (Ninja Gaiden: Ragebound, 2026-12-16)

Port: `<ports>/ninjagaiden` (Pipistrello's `native-pipi` runtime, GPL3 NextOS/Muse). Detail and evidence in
`experiments/2026-12-16-{A-guest,C-primeiro-quadro,D-injecao-primeira-fase}.md` of that port. Result: title and
first stage by capture on the RG43H Pro, ~15 steps/s with diagnostics on.

## Stops in order and what fixed them (each one hid the next)

| Symptom in the log | Cause | Fix (host file) |
|---|---|---|
| `AUDREN_DEVICE_PARAMETER`/unknown revision | audren **REV15** (SDK 19) | accept REV13-15 with the REV12 layout (`audren.h`, `audren_voice.h`) |
| abort when denying `hwopus` | Wwise opens the Opus service even without playing Opus | minimal `hwopus` service via libopus (`hwopus.h`, `ipc.h`) |
| target texture 5/6 rejected | MSAA | 2D target without samples (`nvn_textures.h`) + `nvnCommandBufferDownsample` (entry 401) as `glBlitFramebuffer` |
| stop at a slot without texture | Unity leaves an empty slot | black 1x1 texture (`nvn_render.h`) |
| `pc=0` on a null NVN proc | unknown proc returned as NULL | 256 numbered stubs that print the name and exit (`nvn_bridge.h`): shows which one to implement |
| **blue screen** with everything "real" | NVN 19 does not mark the graphics program in `control+0x70c==0xc`; the host classified it as compute | classify by SPH (`T2_SHADERS=1`); no SPH = compute |
| `ZERO_SHADER_NOT_PINNED` in every new area | shader outside the catalog | run with collection (`collect 1`), import, retranslate (cycle `scripts/cycle.sh`) |
| `NVN_RECEIPT_DIRECTORY` errno 0x11 | random run_id repeated a directory | accept EEXIST; run_id = time of day |
| `CPU_FAULT` with x21=0 in a write loop, after a 16/32 MiB request | **4 GiB alias** (inherited) does not fit Unity's VAMM | larger alias: `NG_ALIAS_GIB=32` + `BC_MEMORY_BUDGET_MIB=1792` |
| `ZERO_R8_RENDER_TARGET_CONTRACT` | Zero's contract requires pool 0x4; Unity uses pool 0xa2 | only log it (`NG_R8_TARGET_RELAXED`), stop if half/scaled/lazy |

## Lessons that apply to other T2 ports

- **Unity memory on T2 = alias, not heap.** No `svcSetHeapSize`; everything comes from `MapPhysicalMemory` (svc 0x2c) in the alias
  (InfoType 2/3). Raising only `BC_MEMORY_BUDGET_MIB` with a 4 GiB alias makes the game crash **earlier** (2048/1792/3285 MiB
  made it worse). First increase the alias (a real Switch has ≥ 64 GiB; the useful limit is not touching the heap at 0x1000000000).
- Unity allocator out-of-memory shows up as a `CPU_FAULT` in a loop writing from a zero pointer right after the allocator's
  `bl`; disassemble with `aarch64-linux-gnu-objdump -D -b binary -m aarch64 --start-address=…` on `main.text.seg`.
- **Inject:** "a" = BTN_SOUTH = Switch **B**; for "Press A" use "b". Confirm by the bits in `HID_SAMPLE`
  (A 0x1, B 0x2, X 0x4, Y 0x8, + 0x400, left 0x1000, right 0x4000).
- Switch Wwise may output through `audout:u` (not only audren): look for `AUDOUT_HOST_OPEN` before concluding "no sound".
- Before blaming the translator on a solid-color screen, check the program classification (`NG_BIND_FRAME`) and the draw's uniform.
- RomFS: `mkromfs.py` + a SHA-256 check of each file (`verify-romfs.py`) avoids chasing a data defect.

## Invisible or scrambled TMP text, and per-list glFinish (12-16)

- **Invisible:** Alpha8 = R8 with swizzle `0,0,0,R`; in GLES3 the host turns the shader wrapper off (`BC_WRAPPERS_OFF`) and nothing
  applied the swizzle. Use native `GL_TEXTURE_SWIZZLE_*`.
- **Scrambled:** an atlas written by the game straight into the pool (flags 0) is Tegra block-linear; the refresh read it linear. Unscramble
  only what the host did not write linearly (copy/WriteTexels). Diagnosis: `MOMO_TEXTURE_STATS=1 MOMO_TEXTURE_THUMB=512`.
- **Slow:** ~13 `glFinish` per frame; `MOMO_SUBMIT_FINISH=0` took the frame from 100 to 70 ms (GPU throttled to 300 MHz
  by heat; `performance` does not prevent it). Check the image by capture when adopting.
- Code: `<ports>/ninjagaiden/src/ng-nx/native-pipi/{nvn_textures.h,nvn_render.h}`. Worth checking in Pipistrello.


## "Frameskip looks like CPU": measure first (Ninja Gaiden, 2026-12-16)
- Ready scripts in `<ports>/ninjagaiden/scripts/`: `cpusample.sh` (CPU per core/thread), `perfrec.sh`
  (`perf record -g`; in perf 6.12 the key is `--sort pid,dso,sym` and `--tid N`), `perfsched.sh` (sched_switch/wakeup → who wakes whom).
  Careful: inside `ssh "..."` escape `\$(pgrep ...)`, otherwise it runs on the PC.
- Typical T2 result: no thread at 100%; the ceiling was the GPU dropping to 300 MHz from heat. Check clocks/temperature in every measurement.
- Cheap replay gain: `COTM_RESOURCE_LOOKUP_CACHE=1` (−30% CPU; the search scanned 4096 textures per draw).
  `getenv` per draw costs ~6% (strncmp): `ng_env.h` / `NG_GETENV_ONCE` in NG's runtime.
- `COTM_ASYNC_FRAME` (parallel replay) is only qualified in Animal Well; in the others it stops with `..._STAGE_PROGRAMS_UNQUALIFIED`.
- A test via `run-test.sh` needs the same `T2_SETTINGS_PATH`/aspect as the launcher, otherwise it measures a different output area.

## Heat, fixed clocks, dock and `use-sleep-for-yield` (Ninja Gaiden, RG43H, 2026-12-16, phase H)
Detail and tables: `<ports>/ninjagaiden/experiments/2026-12-16-H-clocks-dock-texturas.md`.
- **The RG43H (RK3562) cuts the GPU first.** `soc-thermal` uses `power_allocator` (passive trip 75 °C): with factory clocks
  (GPU 900, CPU 2016) the GPU goes to 300 MHz in the 2nd minute and the game drops from 25 to 16 steps/s. **CPU 1416 MHz + GPU 700 MHz
  fixed** hold 20.3 steps/s for 8 min at 75 °C (+25%); CPU 1200 + GPU 800 gives 18.6 (the CPU starts limiting the replay).
  Fixing = `scaling_max_freq` / devfreq `max_freq` with the `performance` governor, restoring on exit
  (`ports/ninjagaiden/console/run-test.sh`, variables `NG_CPU_KHZ`/`NG_GPU_HZ`). Trial: `scripts/clk.sh` + `clksum.py`.
- **`boot.config` `use-sleep-for-yield=25`** (Unity on Switch): `Job.Worker N` and `UnityGfxDeviceWorker` swap yield for
  `svcSleepThread(25 µs)` in a loop → ~7,500 wakeups/s per thread on Linux. To find it: SVC 0xb with `arg0=0x61a8` in the log
  (count per thread) + name at `ThreadType+0x180` (`NG_SLEEP_WHO=1`). Runtime remedy: `NG_SLEEP_MIN_NS=1000000`
  (short sleep becomes 1 ms): same steps/s, −2.7 °C. Applies to every Unity Switch on T2 (Pipistrello and others have the same value).
- **Reduced dock** (`pipi_dock_res.h`, same function in Unity 2022.3.62f3, in NG at `main.text+0xbed798/79c/7b0/7b8`):
  only swaps the 4 1280x720 targets (the game already uses several 960x540): +3% (20.9 vs 20.3). Little gain; not adopted.
- **Textures:** sprites are ASTC 4x4 (0x79) sent compressed to the Mali (1 B/px); the half-resolution + 16-bit scheme of
  `tl2_bc_upload.h` only serves BC→RGBA8 (here ~12 small textures). The volume is in RGBA8 0x25 with flag
  `COMPRESSIBLE` (945 creations, 361 MiB accumulated), probably render targets: reducing requires knowing which ones are never
  targets before touching them.
