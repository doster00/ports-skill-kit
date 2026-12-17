# Render stalled with CPU to spare: target switches and copies on a tiled Mali (G31, G52, 450)

- **Scope:** tiled Mali GPUs. Measured on NSMBW/vgx on the R36S (G31 MP2, GLES 3, 2026-11-29) and by NextOS on TV boxes
  (Mali-450 with GLES 2; Mali-G31 MP1 with GLES/Vulkan). The G52 (RG52, RG43H) uses the same architecture, but the cost was not
  measured on it.
- **How to recognize:** the render thread spends most of its time inside `libmali` (75% in NSMBW). The cost
  follows the number of target switches and copies, not pixels: lower resolution gains little. In NSMBW, each 32x32
  EFB copy costs ~0.7 ms by any method (quad or `glCopyTexSubImage2D`), and 20 copies add up to 13–14 ms per frame.
- **Why:** the GPU only draws each tile at the end of the pass. Leaving a target writes color and depth, and going back reloads them.
  The driver only lets you draw to an FBO after the GPU finishes the previous work on it, so render and GPU run
  in series. The per-pass profile misleads, because it puts the scene cost on the pass resolution. Measure with a switch that turns it
  on and off at run time.
- **What paid off (game, before → after; their numbers, except NSMBW):**
  - Grouping consecutive copies with no draw between them, in a single scene: NSMBW, +4% on the title (`GXV_COPYRUN=1`).
  - Fewer returns to the frame FBO: Tomb Raider Legend (Mali-450), 9 returns of 5–6 ms held ~14 fps.
  - Off-screen targets redrawn once every N frames: Harry Potter 3, 11.8 → 23.0 fps. Star Fox, maps every
    6 frames: 16.4 → 20.8. Metroid, small copies every 2 frames: +0.7 fps. Changes the image: validate with the owner.
  - Round-robin of 3 targets per size, or a ring of 3–4 FBOs, to avoid reusing a texture the GPU is still reading: Metroid
    17.7 → 20.2; MH Tri +5%.
  - One FBO per combination of color, depth and stencil, created once. Never reattach on a live FBO: two clears
    cost 14 ms. Do not have two FBOs over the same color texture: the Ratatouille composite cost ~12 ms.
  - Discard dead depth and stencil (`glInvalidateFramebuffer`), window without depth and clear without scissor:
    MoH +5.7%.
  - Mipmap on static textures: Rayman Origins, 11–12 → 20 fps. Without mips, bandwidth saturated and CPU cost doubled.
  - Cheap probe first: skipping all small copies gives the ceiling of what can be gained (Metroid +3.4 fps).
- **What did not pay off:** sorting opaques front to back, because the GPU already discards occluded pixels (20.7 vs 20.55 ms).
  Also did not pay off: a smaller render area (fixed pass cost of 0.1–0.5 ms), RGB565/4444 target with dithering
  (pattern in the image), FBO per pass and double EFB. In NSMBW: `GXV_POOL_MAX`, `GXV_INFLIGHT=3` and `glCopyTexSubImage2D`.
- **Limits:** ~0.7 ms per switch is the G31 MP2 figure in NSMBW (Fable on the Mali-450 gave 0.68 ms). It is not a universal
  constant: it varies with driver, resolution and content.
- **Source:** NSMBW `<ports>/nsmbw-recomp/rg43h/ESTADO-VGX.md` 0.14–0.16; `../ref/nextos-guia-xbox.md`
  ch. 1.5, 8.5; `../ref/nextos-guia-ps2-gc-wii.txt`.
