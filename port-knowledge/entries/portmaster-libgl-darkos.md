# A PortMaster port with gl4es does not open on our dArkOS (incomplete libgl_dArkOS.txt)

**Symptoms:** "Could not open window", `EGL_BAD_DISPLAY`, or in MonoGame/FNA
`MonoGame requires either ARB_framebuffer_object or EXT_framebuffer_object` (Stardew Valley, 2026-12-08).

**Cause:** our image's `portmaster-e2big.sh` creates `/opt/system/Tools/PortMaster/libgl_dArkOS.txt` without
`LIBGL_ES/LIBGL_GL/LIBGL_FB`. The launcher uses that file instead of `libgl_default.txt`, `LIBGL_ES` stays empty,
the `SDL_VIDEO_GL_DRIVER=.../gl4es` block does not run and SDL picks the system GL (no desktop FBO).
On an armhf port, the same script also injects a 64-bit `LIBGL_GLES` (Iconoclasts).

**Fix in the launcher** (before `if [[ "$LIBGL_ES" != "" ]]`):

```bash
[ -z "$LIBGL_ES" ] && export LIBGL_ES=2
[ -z "$LIBGL_GL" ] && export LIBGL_GL=21
[ -z "$LIBGL_FB" ] && export LIBGL_FB=4
```

**Fix in the system (not done, pending authorization):** make `libgl_dArkOS.txt` start with `source libgl_default.txt`;
skip `LIBGL_GLES` when `PORT_32BIT=Y`.
