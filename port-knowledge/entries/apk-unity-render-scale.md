# Unity APK on dtr-loader: Unity always renders at screen resolution — render scale and per-pass GPU profile

Measured on Death's Door (Unity 2021.3.35f1 IL2CPP APK, portgen `dtr-loader`), RG43H, 2026-12-16.
Project `<ports>/deathsdoor` (`STATUS.md`, section "Per-pass GPU profile + render scale").

## How to recognize it
- FPS does not change with `DTR_RES`/`SC_SCREEN_W`, and the tempting conclusion is "it does not depend on pixels".
  **Check the real viewport** first: dtr-loader hands Unity the `SDL_GL_GetDrawableSize` of the KMSDRM window
  (full screen) and ignores `Screen.SetResolution` (on Android it would go through Java). Mobile games usually ask for
  1/2 or 3/4 of the screen in "performance" mode and end up at full resolution.
- Look in the IL2CPP dump for calls to `Screen.SetResolution` (in Death's Door: `TouchControlConfig.ApplyPerformanceGraphics` →
  `SetHalfScreenResolution`).

## Fix (port adapter, `experiments/adapter/dtr-adapter.c`, `rs_*` functions)
- Interpose `SDL_GL_GetDrawableSize` (LD_PRELOAD) returning the reduced size.
- In the interposed `glBindFramebuffer(..., 0)`, replace 0 with an FBO of our own (RGBA8 renderbuffer + D24S8) of that size.
- Before the swap: scissor off, LINEAR `glBlitFramebuffer` from the FBO to the real 0, restore; after the swap, rebind Unity's FBO.
  The adapter's video/cursor draw on the real FBO 0 after the blit.
- `glInvalidateFramebuffer` with `GL_COLOR/DEPTH/STENCIL` (window enums) is translated to the FBO attachments.
- GL functions via `SDL_GL_GetProcAddress` (libGLESv2 comes from SDL's dlopen; `dlsym(RTLD_NEXT)` = NULL).
- Death's Door: 0.5 → title 10.4–11.8 → **15.7–16.3 fps**; 0.75 → 11.8–12.9. After that the bottleneck becomes UnityGfx CPU.

## Per-pass GPU profile (`gp_*` probe in the same file, `DTR_GLPROF=1`)
- Cheap per-frame counts (draws, vertices, binds) and, on frame N, a timed `glFinish` at each FBO bind; lists the attachments of
  each FBO (`glGetFramebufferAttachmentParameteriv`: type, bits, float/unorm) and the viewport of each pass.
- **On Mali, per-draw `glFinish` is misleading** when the FBO has heavy MRT: ~9 ms per draw regardless of vertices (tile
  resolve and reload). Measure per pass; the per-draw method in [gpu-per-draw-game-shaders.md](gpu-per-draw-game-shaders.md) holds for simple FBOs.
- Unity erases shaders after linking: `glGetShaderSource` returns empty. Keep the text at `glShaderSource` and tie it in at `glAttachShader`.
- Signs of a game that is heavy for Mali: deferred G-buffer (4 MRT with RGBA16F), RGBA16F HDR chain, shadows rendered twice, ~2 M vertices.
