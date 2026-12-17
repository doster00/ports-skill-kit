# Logic speed and presentation rate on the R36S

In the WiiCompiled recompilation of Mario Wii with VGX, title-screen trials recorded a game thread close to filling one core. Reducing resolution or turning off vsync had little effect. Increasing frameskip reduced the image rate without improving the estimated step rate. PGO improved title presentation by about 14%, but the in-match gain still needs to be measured on the same build.

Separate presented frames per second from logic steps per second. In recompilations with frameskip, use a logic counter or a measure of game time to confirm the real speed. Record temperature, frequency and cap alongside the capture. In World 1-1, with an earlier build, the CPU dropped from 1248 to 1008 MHz during profiling, which can confound a short A/B. Compare the same scene and the same thermal band.

Local source: `<ports>/nsmbw-recomp/rg43h/ESTADO-VGX.md`, sections 0.5–0.12, and profile `rg43h/vgx-tools/out/r36s-world-1-1-378519ae/`. The numbers depend on the build and device measured.

Later in-stage collection on PGO `4f203433`: 36.08 steps/s from the `dSys_c::execute` counter and 18.08 images/s. The CPU was at 1296 MHz in 56 of 59 samples. The profile distinguished the game thread (63.6% of a core) from the renderer (67.5%). Selecting the thread by cycles alone would have given the renderer's result. Investigate both stacks and measure waits before saying which stage limits the logic. Evidence in `rg43h/vgx-tools/out/r36s-pgo-4f203433-live/` in the same project.

## Retrace quantization hidden by audio (2026-11-29)

With battery saver (one frame drawn every two steps), the title ran at 20.0 images/s = 40 steps/s: the steps
alternate exactly 1 retrace (no draw) and 2 retraces (with draw). The sleep in `VI_HLE_WaitForNextRetracePoll`
measured 0, which seemed to say "no quantization". But `main` waited for the retrace at every step on a queue, and that wait
was filled by the scheduler's idle loop running the audio callback (game code). **To see quantization, count
retraces per step and the interval between steps (logger called in `dSys_c::execute`), not just the scheduler's sleep.**
Consequence: the stable rate is 20 or 30; small gains do not show until the pair of steps fits in 2 retraces.

## Render limited by EFB copies on a tiled GPU (Mali-G31)

In vgx (GLES), 75% of the render thread was inside `libmali` and `CopyTex` accounted for ~40% of it. `GXV_GLSTATS`
showed 46 target switches per frame. Decoding the FIFO (BP register `0x52` with rectangle `0x49/0x4A`), NSMBW
does 28 32x32 copies per frame: the animated tiles. Each copy closed the EFB scene, and each clear opened another; on a
tiled GPU that writes and reloads the whole framebuffer. Grouping consecutive copies with no draw between them (all
copies, then the atlas blits, then the clears; `GXV_COPYRUN=1`) gave +4% on the title. For another GX game in vgx:
run `GXV_GLSTATS` and count scenes per frame before blaming the game's CPU.

After grouping, the 20 32x32 copies still cost 13–14 ms per frame (timed in the backend), ~0.7 ms
each, on the dArkOS Mali-G31 blob (R36S): the cost of a render-target switch in that driver is fixed and high, almost
independent of size. Count target switches, not pixels. A larger FBO pool (without re-attaching textures) changed
nothing. TLB misses were ≤2% of cycles (and the R36S 4.4 kernel has no huge pages). Doing the copies with
`glCopyTexSubImage2D` instead of a drawn quad was slightly more expensive (~0.75 ms each). Half render resolution
(`GXV_RENDER_SIZE=320x264`) gave +10% in one stage (22.1 vs 20.0 images/s), but the image stretched to 640x480 is
too jagged for the owner, and the SoC started heating up to 84 °C with drops to 1008 MHz.

Ruled out by measurement: decoding the FIFO on a dedicated GX thread. The game calls `GXDrawDone` twice per step and
waits; the GX thread only ends up waiting for the render in its place (18.1–18.7 vs 19.4 images/s). Vsync off and
3 frames in flight did not change anything either. Evidence: `rg43h/vgx-tools/out/r36s-copyrun-8cf9aeeb/RESULTADO.md` and
`ESTADO-VGX.md` section 0.14.
