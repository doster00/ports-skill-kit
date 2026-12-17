# Optimization with no effect: first find who limits (game thread, render or GPU) and measure properly

- **Scope:** method from the NextOS guides (Xbox and PS2/GC/Wii, `../ref/`). They measured it on Amlogic TV boxes (A53 + Mali-450 or
  Mali-G31 MP1) and it was partly confirmed on our NSMBW/vgx on the R36S (G31 MP2). Applies to any recompilation or loader with
  one game thread and one render thread.
- **How to recognize it:** CPU optimizations yield 0–3%, the rate sits at a fixed step (20/30) or the gain disappears between
  runs. In their Rayman Origins, weeks of CPU work gave 0–3%. The cause was textures without mipmaps
  saturating bandwidth.
- **Tests that separate the three causes:**
  - GPU: a switch that reduces every draw to 1 pixel, or replaces every texture with 1x1. If the rate rises a lot, the limit is the GPU.
    A fence probe separates GPU time from the render thread's busy time.
  - Driver: do not emit draws.
  - Game thread: per-function stopwatch in the main loop and a trace of the waits (working × waiting). If the CPU sum
    of both threads equals the frame time, they are in series.
  - Candidate function: compare in isolation against the original, requiring bit-identical output, and measure on the real processor.
    In the guide, one candidate lost 7% under QEMU and gained 6.7% on the A53.
- **Where the limit sits on the Mali-G31 (measured by them):** with GLES, the render (Black: render 30 ms, game 18 ms per frame).
  With Vulkan, the GPU and then the waits. On the Mali-450, almost always the game thread. On our NSMBW on the R36S it is also the
  render (`r36s-vgx-logic-frameskip.md`).
- **Measurement ruler:**
  - ABBA: measure A, B, B, A on the same scene. A gain from a single run does not count. Their noise was ±0.7 ms (Sea of Stars,
    Vulkan) and up to ±30% between launches (Driver).
  - Check in the log that the switch was applied: three Batman Begins runs of theirs ran without the switches.
  - Measure the right scene. Menu, pause, video and death slow motion falsify the speed.
  - Record the **GPU frequency and temperature** in every measurement. On the S4's G31, the GPU got stuck at 400 MHz
    (utilization always read 0) and dropped from 800 to 400 MHz after heating up, without returning until reboot: the same fight gave
    23.4 × 13.2 fps. Only compare A with B at the same frequency.
  - Read-only cooldown gate: wait for ≤70 °C for up to 240 s, with at most 150 MiB of swap. At 83 °C their CPU
    dropped to 1 GHz. Our `cmpbin2.sh` waits for <62 °C.
  - Keep screen capture and pixel readback out of the measurement window; in their Ratatouille, the capture caused the spikes.
  - Their rule: internal resolution never below 640 wide, not even to measure.
  - Memory also drops FPS: about 16 thousand live GL buffers give error 1285 on an 850 MB device.
- **Mali-G31 facts with GLES (measured by them):**
  - `mediump` in the vertex shader blows up 3D geometry with no error in the log, because the G31 honors the 10 bits. Use `highp` in the
    vertex stage and `mediump` in the fragment stage (FP16, fast).
  - The driver answers "OpenGL ES 3.2" even in an ES 2 context. The version string does not tell which context was created.
  - The program-binary cache worked on the S4 (r37 driver) and not on the R36T RK3326: 22.7 s of compilation at every launch.
  - Fable on the R36T: libs with `patchelf`; `LD_LIBRARY_PATH` only on the game process, because exporting it in the whole script gave
    "Bus error" in `sleep`/`rm`; EGL/GLES/GBM pointed at `libMali.so`; `SDL_KMSDRM_ATOMIC=0` against
    "Failed to issue atomic commit on pageflip".
- **Limits:** the numbers come from other hardware (TV box on mains power). A battery handheld heats up and lowers the clock
  differently. Use the method and measure again on the device.
- **Source:** `../ref/nextos-guia-xbox.md` ch. 1.6, 5.7, 7.1, 8.1, 8.8; `../ref/nextos-guia-ps2-gc-wii.txt` (measurement
  rules); NSMBW `<ports>/nsmbw-recomp/rg43h/ESTADO-VGX.md` 0.14–0.15.
