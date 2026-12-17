# Performance: locate before fixing

Use `tools/handheld/handheld.py` and its README, shared with the dArkOS skill.

## Cycle

1. Choose a repeatable scene/save/action, a warm-up and a duration. Record resolution, FPS cap, quality, backend and versions. Do not compare a menu with combat.
2. `probe` on the device detects the available files/resources; the presence of perf does not guarantee permission or a working PMU.
3. `collect` for 30–60 seconds provides CPU per TID, frequency/temperature, memory, page faults and I/O. Start at 1 Hz. The collector does not start or stop the game.
4. Open `summary.json`; if one thread concentrates the CPU, use `profile` on the relevant PID or TID. CPU samples do not directly show where a thread slept.
5. Keep `perf.data`, maps and the matching binary for symbolization. Without symbols, report library/address; do not invent a function. Generated/JIT code and libraries loaded by custom loaders may need extra maps/symbols.
6. If waiting is the suspect, choose a short scheduling capture or lock instrumentation. `strace`/ftrace can disturb the process; use filters and a limited duration, not continuous global tracing.
7. Make one isolated change, repeat the scene and `compare`. Confirm visuals/audio/controls; compare collection on and off and repeat runs to tell noise from gain.

## Reading it correctly

- CPU uses a scale where 100% = one busy logical core. A process can exceed 100%; a thread can migrate between cores. A thread at 88% proves neither serialization as the cause nor a need to parallelize.
- A sampled profile shows share of the samples, not the exact time of each call. Inclusive stack costs overlap; do not add them up as exclusive.
- Low frequency + high temperature is a hint, not isolated proof of throttling. Also read the limits/governor and available events.
- Presentation FPS proves neither the image nor useful work. Measure intervals at an explicitly identified point. The importer accepts `frame_ms` from external instrumentation; it does not fabricate FPS from CPU.
- Missing GPU or frame metrics are `null`/a limitation. Do not conclude CPU-bound just because there is no GPU counter.
- Lowering the resolution can help separate costs, but it also changes CPU work; on its own it does not demonstrate a GPU bottleneck.

## Methods already validated in ports (Dec 2026)

- **Ceiling first:** find out whether the limit is the game thread, the render thread, the GPU or presentation (1 pixel per draw, ABBA,
  fixed frequency). A rate stuck on a step (20/30) is usually presentation/vblank, not work. `port-knowledge/entries/find-the-ceiling-and-measure.md`.
- **Frame by frame in Unity (ua_host):** `UA_FRAME_LOG` + `tools/device/framesum.py frames.txt <from> <to> [target_ms]` classifies
  each slow frame as GC, swap, page fault, read or nothing, with temperature and clocks in the window.
- **GPU per draw:** glFinish per draw only in a diagnostic build (e.g. `GB_FBO_STATS=3`); the cost is usually in 1–3 shaders.
  `port-knowledge/entries/gpu-per-draw-game-shaders.md`.
- **Clocks and heat (RK3326):** `port_clocks.py` (third party, from the Infernax zip) pins DDR 666/GPU 520 with a back-off at 82 °C. Compare
  runs only at similar temperatures; record `thermal_zone*` before and after. A gain that disappears on the second run is heat.
- **Memory:** RSS + swap at the peak; Mali GPU in `/sys/kernel/debug/mali0/gpu_memory` (shows up as file-rss);
  Vulkan per object with `tools/gpu/vkmemlog/` (via `LD_LIBRARY_PATH`, not `LD_PRELOAD`).
- **Waiting without CPU:** uprobes (`perf probe`) in IL2CPP/native show where the game is stopped; they do not work for a `.so` mapped rwx
  by a custom loader (use gdb). `port-knowledge/entries/il2cpp-uprobes-perf.md`.

## Instrumenting our loaders

Optimized build with separate symbols; keep the build-id and symbols of the version that ran. Consider `-g -fno-omit-frame-pointer` in a diagnostic build, checking the effect on performance. `fp` depends on frame pointers; `dwarf` depends on unwinding support and increases volume/overhead. Do not recompile the closed game on assumption.

Add optional monotonic counters/timers for texture uploads/conversions, shader compilation, API translation, audio and presentation wait. Aggregate periodically; do not log every hot call. Avoid GPU flush/sync just to measure CPU: submission time is not GPU duration. Leave instrumentation off by default.

Technical sources: https://www.kernel.org/doc/html/latest/admin-guide/perf-security.html and https://github.com/torvalds/linux/blob/master/tools/perf/Documentation/perf-record.txt . Look up current details only when needed.

## Thermal and CPU ceiling (2026-12-16)

- Sample the GPU `cur_freq`, the CPU `scaling_cur_freq` and the temperature every 5 s; the devfreq `load` is misleading.
- `min_freq = max_freq` changing on its own on the GPU = `power_allocator` (trip 75 °C), not a daemon. A CPU cap in the launcher, restored
  in `trap EXIT`, yields more q/s than the maximum clock: Death's Door 1608 MHz → 13.6–15.4 q/s; Ninja Gaiden CPU 1416 + GPU 700 = 20.3.
  Entry: `port-knowledge/entries/cpu-cap-thermal-budget.md`.
- Before concluding "does not depend on pixels", check the real viewport (`port-knowledge/entries/apk-unity-render-scale.md`).
