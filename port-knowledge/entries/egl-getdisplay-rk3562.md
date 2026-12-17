# EGL init failed (0x3000) on RK3562 with a port made for the R36S

- Scope: libmali g52-g29p1 (RK3562: RG43H/V, RG52), R36S XBE recomp ports: Red Dead Revolver (Nov 2026) and
  NFS Carbon (`nfsc-carbon`, 2026-12-01: same lib, same launcher block, 30 fps on the RG43H).
- Recognize: `EGL init failed (0x3000)` or EGL_NO_DISPLAY with no error; the game does its own DRM/GBM and calls `eglGetDisplay(gbm_device)`.
- Cause: the R36S libmali only has GBM; the RK3562 one has X11+Wayland+GBM and, without `DEFAULT_DISPLAY` in its config,
  falls back to the "linux" winsys. The `DEFAULT_DISPLAY=gbm` environment variable does **not** work.
- Fix: own `libEGL.so.1` (NEEDED libMali.so) that replaces `eglGetDisplay` with `eglGetPlatformDisplay(EGL_PLATFORM_GBM_KHR)`;
  the launcher puts the folder in `LD_LIBRARY_PATH` only when `gpuinfo` says G52. Confirmed on the RG43H by the user.
- Related: a third-party port with an embedded `libMali.so` that falls into EGL → use the firmware's libmali (`display.mali = firmware` in apkport).
- Source: memory `rdr-revolver-rk3562`; shim source in WSL `~/rdrfix/eglfix.c`.
