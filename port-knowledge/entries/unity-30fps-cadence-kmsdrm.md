# Unity at 30 fps with stutter despite spare CPU and GPU (SDL KMSDRM)

- Scope observed (device, firmware, backend, build and date): RG43H (RK3562, Mali-G52, 60 Hz panel), dArkOS 1.13,
  pmunity `android` route (ua_host armhf, SDL KMSDRM, `UA_FRAME_RATE=30`), Infinitevania (Unity 2022.3.62f3 Mono), 2026-11-30.
- How to recognize it (symptom or signature): game locked at 30 fps that is "not smooth"/stutters; the log's `[fps]` gives 31-33 fps
  (above the cap) with almost every frame `late`; profile (`UA_PROF`) with UnityMain and the render thread far from 100%;
  the intervals of the `swap` lines in `prof-N.txt` spread between 20 and 36 ms instead of ~33.
- Test that tells this cause from another: histogram of the profile's `swap` intervals
  (`python <ports>/infinitevania/scripts/swap-hist.py prof-1.txt`). Spread with spare CPU/GPU = cadence; concentrated at 33 with
  tails at 50 = no headroom (then reduce work: render size, cameras, effects).
- Observed result and practical implication:
  - Unity Android, without Choreographer/Swappy (pmunity keeps them off on PC data), paces
    `targetFrameRate` by clock and compensates late frames with short frames.
  - `UA_SWAP_INTERVAL=2` is accepted (`[gl] swap interval 2: set`), but SDL KMSDRM ignores intervals > 1: nothing changes.
  - Fix: `vsyncpace.so` (LD_PRELOAD only on `ua_host`, which imports `SDL_GL_SwapWindow` from libSDL2). Before
    each swap, it reads the vblank counter (`DRM_IOCTL_WAIT_VBLANK` on `/dev/dri/card0`, relative 0) and waits (absolute)
    until N=2 vblanks after the previous frame. Result: 30.0 fps, ~2 late frames in 300 (before, most were
    out of rhythm); the user confirmed "much better".
  - Source: `<ports>/infinitevania/patch/vsyncpace/vsyncpace.c` (zig cc, glibc 2.17, armhf).
    Options: `VSYNCPACE=0`, `VSYNCPACE_N`, `VSYNCPACE_CRTC`, `VSYNCPACE_LOG=1`.
- Limits and what to check before reusing: only makes sense with headroom (frame < 33 ms); `ua_host` architecture
  (armhf here; for `ua_host64` build aarch64); SDL path (on the fbdev path pmunity has `UA_FB_PACE`); check
  `[vsyncpace] 2 refreshes a frame, crtc 0` in the log. Not tested on other panels or with `UA_PRESENT_THREAD`.
- Source (project, file, experiment or link): `<ports>/infinitevania` (STATUS.md, `captures/prof-camfix.txt`
  before, `captures/prof-vsyncpace.txt` after).
