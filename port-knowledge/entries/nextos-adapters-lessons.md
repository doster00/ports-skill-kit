# NextOS/Portlandia adapters (9 Years of Shadows, Elderand, Berserk Boy): what to reuse

- Scope: third-party zips studied on 2026-12-06 (9 Years of Shadows, Elderand, Berserk Boy packages), target R36S/RK3326.
  Read-only study of the adapter scripts and sources; 9 Years and Elderand ship game assets in the zip (do not redistribute, do not copy into our packages).
- Routes: **9 Years** (Unity 2022.3.28f1) and **Elderand** (Unity 2021.3.45f1) = **Android APK** on their own host (`ST_*`, bionic→glibc), not Switch.
  **Berserk Boy** = **Switch** base v0 (010024C01BAD0000, GameMaker YYC) on its own host `berserkboy-nx` that maps the NSO segments + RomFS, GLES3.

## Memory on the R36S (applies to Chained Echoes, Hades, Swords of Ditto)

- **They do not touch the firmware's zram0.** `compat/session-zram.sh`: if RAM < 1.5 GB and swap < 512 MB, it creates an **extra zram per session**
  (`cat /sys/class/zram-control/hot_add` → `/dev/zramN`, disksize 512 MB, mkswap, swapon) and removes it at the end (`swapoff` + `hot_remove`).
  Safer than our `swapoff`+`reset` of zram0 (does not lose what the system already had there and does not leave the firmware altered if the game crashes).
- `compat/memory-session.sh`: during the game `page-cluster=0`, `swappiness=100` (or 60 in 9 Years), `min_free_kbytes>=16384`,
  `vfs_cache_pressure=50`; everything restored in `trap EXIT`. `MALLOC_ARENA_MAX=2`.
- Elderand `memory_guard.c`: watches MemAvailable; < 28 MB for 2 s → SIGUSR1 (the game does `malloc_trim` + `UnloadUnusedAssets`); it only kills
  when RAM and zram are exhausted (avoids hanging the kernel). Biome change → asynchronous `UnloadUnusedAssets` + `malloc_trim(0)`.
- `page_warm.h`: reads ~32 MB of `libunity`/FMOD/banks at idle priority on the title screen (stops if free < 140 MB) → fewer page faults on the microSD.

## Clocks (port_clocks.py, RK3326)

- DDR 666 MHz **first**, then GPU 520 MHz, CPU up to 1512 MHz; staged thermal guard (82 °C CPU 1104 MHz, 85 °C GPU 300, 88 °C DDR 528;
  resumes below 76 °C after 15 s). Saves and restores the exact governors/min/max. Never changes voltage.
- To check on our R36S dArkOS before copying the idea: which devfreq nodes exist and what the firmware already pins.
- **Checked and used (2026-12-07, Olija on the R36S):** the copy from the Infernax zip (`INFERNAX.zip` →
  `infernax/port_clocks.py`, sha256 `0c85246c…`) is another version: guard at 82 °C (GPU 400 + CPU back to the previous maximum),
  84 °C DDR 528, resumes below 78 °C after 45 s; CPU only raises the maximum if the top is ≤1296 MHz. The R36S dArkOS has `dmc`
  (`dmc_ondemand` 528–786) and `ff400000.gpu` (`simple_ondemand` 400–520): the script **pins DDR at 666 (below the 786 that
  ondemand reaches)** and GPU at 520. Exact restoration checked (governors/limits before = after). Use in a PortMaster
  launcher with `$ESUDO`: `start`, `guard $$ &`, `restore` on exit and in `trap EXIT`: `<ports>/olija/port/Olija.sh`.
  Note: the R36S reaches ~80 °C in 30 s of load and the guard drops the GPU to 400 and never returns (it never stays 45 s
  below 78 °C); the kernel also drops the CPU to 1008 MHz. Gain measured together with 30 fps (not separated):
  frames >50 ms 130 → 79 in 170 s of a stage (`<ports>/olija/experiments/2026-12-07-ritmo-relogios-quadros.md`).

## Graphics/CPU (Unity APK, Mali-G31 r13p0)

- World at 480x360 (scale 0.75) and UI at 640x480; single FBO with 1:1 "zero-blit" when canvas = panel; `glInvalidateFramebuffer`
  with an attachment cache (the r13p0 driver crashes if the attachment does not exist); shadowed GL state (no `glGet*` per frame); single clear on FBO 0.
- Persistent shader binary cache, invalidated by the driver signature.
- IL2CPP: Boehm GC turned off mid-stage, collection on room change or heap > 92 MB; `FindObjectsByType` with `SortMode.None`
  (patch verified by the prologue); URP 2D without HDR/bloom/shadows/MSAA; `targetFrameRate=60`, `vSyncCount=0`.
- FMOD → SDL at 44.1 kHz, SPSC ring, rate control ±0.8% (no clicks from drift).

## Switch GameMaker YYC (Berserk Boy → apply to Crypt Custodian)

- ARM64 stubs without trap for `memset` (< 1 MiB) and reading `CNTVCT_EL0` (rescales the Switch's 19.2 MHz); native 640x360 render;
  GLES state cache; `glInvalidateFramebuffer`; 4-core affinity; monotonic 60.0 pacer; AudioOut audio without underrun.
- Measured by them on the R36S Max: title 60, stages 35–54 fps (base 29–42). Our Crypt Custodian on the R36S: stage ~29.5 fps, CPU bound.

## Other

- R3 (or L3+R3) toggles an FPS counter that always starts hidden; `capture.req` takes a screenshot on demand.
- Lock `/tmp/ports-android-display.lock` prevents two games fighting for the screen.
- `native-graphics.sh`: on the RK3326 kernel 4.4 it points `libEGL/libGLESv2/libgbm` to the firmware's `libMali.so` in a directory under `/tmp`.

## Borderlands 2 (PS Vita → NextOS, studied 2026-12-07)

- Third-party package (3.3 GB): **Vita** (eboot.bin + GXM), closed runtime `bin/borderlands2-nextos` + `lib/libmk-nextos-gl.so.0`
  (same family as the GoW Vita runtime), **GLES2/Mali-450**, pre-translated shaders (`shaders-v36-*`, includes CPU vertex
  `libborderlands2-cpu-vertex.so`). The package ships game data: study only. Only `adapter/run-borderlands2.sh` and `nxport.json` were read.
- What they measured (adapter comments, at ".85"):
  - **Fully asynchronous GL lane** (`BORDERLANDS2_ASYNC=1`): 6.5 → 9.3 fps in game. It is the same cut of overlapping game and replay
    that torchlight2-nx lacks (STATUS phase E).
  - No `glFlush` mid-frame at end of scene/`sceGxmFinish`: 10.4 → 10.8 fps.
  - **Comparison with backoff**: stable buffers/textures are only re-compared every 2, 4, 8 presents (12.5 → 1.6 MB/frame, 4.3 → 5.7 fps).
    Useful for any loader that mirrors guest GPU memory (T2/NVN `lazy-gpu-upload`, GXM).
  - Per-page write protection (`MK_WRITE_WATCH`) was neutral: they left it off.
  - Exclusive GL core: pulseaudio threads leave core 3 during the session (masks saved and restored); +4 fps
    measured on the Mali-450 (UMVC3/GoW recipe). More core isolation of the process threads: +0.78 fps.
  - Draw distance at 1/4 via the **game's own config** (alternate Coalesced_INT through `BL2_PATH_OVERRIDE`, without changing the original)
    = 640x360 profile. Look for the equivalent in the game configs before touching the renderer.
  - A single fragment shader is skipped by hash (black planes behind the ice), visually approved, with a variable to turn it off.
