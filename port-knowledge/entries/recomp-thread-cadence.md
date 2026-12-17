# Slow or out-of-rhythm static recompilation: cadence, logic-only steps, threads and PGO

- **Scope:** static recompilations with fixed-step (60 Hz) logic and one render thread: Xbox (XBE Recomp),
  Xbox 360 (XenonRecomp, ReXGlue), Wii/GC (WiiCompiled). The numbers are NextOS's on a TV box, unless stated otherwise.
- **How to recognize:** FPS and logic speed move together, the step locks at 15/20/30, the game thread sits
  "ready without a core", or a GPU wait function puts game and render in series.
- **Cadence:**
  - Keep the logic at the original rate, checked against an external source (console video). Draw 1 frame every
    2–4 steps. Use limited credit, spread-out skips and always draw the first frame of the world.
  - The clock surplus carries over to the next iterations: 007 FRWL, 9.27 → 12.63 fps (+36%).
  - The controller decides by the delay against the 60 Hz grid, not by the rate in a window (USF4).
  - Not every game accepts logic at 60. Fable has a fixed 15 Hz world. Ninja Gaiden advances 1 step per loop turn,
    and an update counter is not speed: validate with real displacement.
- **Cheap logic-only step (the biggest gains):**
  - The render pass does not run on a skipped frame: HP2, 7.4 → 12.5 fps; ~670 draws thrown away per step.
  - Tasks that only serve the image run only on drawn steps (minimum 1 in 6, with the time step
    multiplied): USF4, fights from 11–14 → 24–26 fps.
  - Native engine frameskip (~30 render functions return early): Ninja Gaiden, 18.8 → 21.8.
  - The "GPU idle" barrier called in the logic-only step put game and render in series: Tomb Raider Legend,
    8.0 → 9.5.
  - Cutting at the source (the game does not even create shadow, reflection, particle): +17% to +41% in several games. If the cut ruins the
    image, it is not a gain.
- **Threads:**
  - Render alone on the last core and the rest on the others. The mask must be applied before creating threads, and a
    thread created by a pinned one is born pinned (Dino Crisis 3: SDL workers stuck on the game's core).
  - Fewer wakeups: whole non-alertable sleep (not in 2 ms slices), polling that stretches to 4 ms and a 3 ms timer
    slack. Indiana Jones: preemptions 2,400 → 550/s, +2 fps.
  - Workers sleep on `futex`, not `sched_yield` (15 thousand switches/s each). Frame swap on its own thread: USF4,
    15 → 23 fps.
  - Did not pay off: real-time priority, short `Delay(0)` (dropped to 1.3 fps), busy-waiting in a critical section and
    moving audio and kernel threads off the game's cores.
- **PGO (+3.6% to +11% for them; +13% in our NSMBW):** generate and use the profile with the same toolchain, `llvm-profdata` and
  instrumentation library. The profile is only written on a clean shutdown. Zero the padding of structs used
  as shader hash keys: with LTO/PGO, stack garbage turned into thousands of programs (Indiana Jones at 1 fps).
- **Recompilation pitfalls:**
  - ReXGlue/reNut: after remapping hooks, redo the direct calls (`direct_calls.py --redo`/`--check`); otherwise,
    black screen with no hook running.
  - Thread stuck in a free critical section (lost wakeup): wait in 20 ms slices and atomic acquisition on wake.
  - In our WiiCompiled, changing `PPC_NATIVE_OVERRIDE` requires retranslating (see `cpu-instruction-fetch-pgo.md`).
- **Limits:** each number is valid for its game and scene. What transfers most is the order of attack, not the gain.
- **Source:** `../ref/nextos-guia-xbox.md` ch. 5.6, 5.8, 7.5–7.6, 8.2–8.3, 8.7, 8.9.
