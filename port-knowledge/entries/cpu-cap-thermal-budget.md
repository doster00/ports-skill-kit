# A CPU cap gives the GPU a thermal budget (RK3562/RK3566, power_allocator)

Validated on Death's Door (Unity 2021 APK, dtr-loader) on the RG43H, 2026-12-16. Same finding as Ninja Gaiden (T2) and dArkOS's `gpu-cpucap`.

## Symptom
- Game stuck on the GPU with fps dropping after ~25 s; the GPU's `cur_freq` jumping 900 → 500 → 300 MHz with the `performance` governor.
- **The GPU's `min_freq` and `max_freq` change by themselves during the game (min = max)**: it is not a daemon, it is the `power_allocator` of
  `soc-thermal` (75 °C passive trip) setting a limit through the `thermal-devfreq-0` cooling device. Writing `min_freq` does not hold.
- The devfreq `load` reading is misleading; sample `cur_freq`, `scaling_cur_freq` and the temperature every 5 s.

## Fix
Limit the CPU's `scaling_max_freq` only during the game and restore it in the launcher's `trap EXIT` (see
`<ports>/deathsdoor/portgen/Deaths Door/port/deathsdoor/launch.sh`, `DTR_CPU_MAX`). Death's Door, in game:

| CPU max | GPU in game | fps |
|---|---|---|
| 2016 (free) | 300–500 | 9.8–12.8 |
| 1608 | 800–900 | 13.6–15.4 |
| 1416 | 800 | 13.2–13.3 |
| 1800 | 300–500 | 11.1–11.3 |

Find the step per game: a CPU that is too low starts to hold back the render thread (on DD's title screen, 1416 < 1608).
Always compare in the same thermal state (back-to-back runs at 78 °C give ~1 fps less).

## Measure in the game, not on the title screen
Death's Door's title/cutscene gave 18 fps and the game 13–15; the 1416 cap only looked worse on the title. Script with A injected
via evdev (gets through title, menu and dialogs) and captures at 60/90/120/150 s:
`<ports>/deathsdoor/scripts/ddgame.sh` + `scripts/inject.py` (from Pipistrello; ignores touches while ES is active).

## Side lesson: libmali index scan
`perf record -g -t <UnityGfx>` showed 32% of the thread in a NEON min/max loop of `libmali-bifrost-g52-g29p1.so` (+0x42d5b4):
the driver recomputes the vertex range of every `glDrawElements` whose index buffer was rewritten with `glMapBufferRange`
(Unity: ~100 draws/frame, ~516 KB). A RAM shadow + `glDrawRangeElements` (`DTR_IBSHADOW=1` in DD's adapter) removed the loop
(−23% CPU on UnityGfx, title +5%), but **broke the HUD** (UI meshes became slivers) and gained nothing in game:
it stays off. A useful, safe probe: `DTR_IBPROF=1` (counts draws/indices per frame, rewritten buffers and by which path).
