# NextOS native Switch (PORTLANDIA adapter, 20XX case): trap-based loader + EGL/GL or NVN → GLES

Switch family on ARM Linux consoles used by NextOS (Terminator 2D, Momodora, Mega Man, Animal Well in progress, 20XX).
**It is not a recompilation**: an AArch64 ELF (`loader.c` + `entry.S`) maps the original NSOs at the Switch addresses, lets the game's `rtld` relocate,
swaps `svc`/`mrs tpidrro_el0`/`cntvct` for `brk` handled in `SIGTRAP` (HLE of Horizon and the IPC services) and connects video to the firmware's GLES
(SDL2/EGL or fbdev). Sources are published as GPL3 inside the package (`20xx/source/adapter-sources.zip`); a copy is kept in `terceiros/nextos-20xx`.

- Scope: sources read on 2026-12-02 (third-party 20XX package, title `0100749009844000` base v0). Nothing ran on our side.
  Author: `testing`, "cierres al entrar en partida"; target R36S/R36Max (RK3326). The RG43H is not a target.
- **Limit:** study only the adapter code and scripts. Switch games, keys and firmware come only from the user's own console/cartridges,
  dumped by the user. Never reuse or redistribute keys or game data that a third-party package may have bundled.
- Full study, list of the 272 NVN functions handled, and comparison with our host: `<ports>/animal-well/docs/NEXTOS-FONTES-20XX.md`.

## Two kinds of Switch game, two costs

| The game draws with | How to recognize it | What the adapter does | Cost |
|---|---|---|---|
| **NVIDIA OpenGL/EGL** embedded (20XX) | `subsdk*` with `opengl.nss`, `eglGetProcAddress`, `glDrawElements` | trampoline `ldr x16,#8; br x16` at the exported EGL/GL entries (42 in 20XX, checked by opcode and module SHA-256) + table in `eglGetProcAddress`; translates desktop GL → GLES (DSA, BC on CPU, BGRA, `#version 120` → ESSL 1.00) | low: no binary-shader translation |
| **NVN** (T2, Momodora, Animal Well) | `nvnBootstrapLoader`, `nvnDeviceGetProcAddress` | per-function veneers; builders go to the original SDK; commands recorded and replayed in GLES2 at submission; Maxwell shaders matched by SHA-256 to GLSL ES pre-translated on the PC | high: per-game shader catalog |

## Performance recipe for a weak GPU (RK3326)

- 20XX: internal render 640x360, `XX_FBO_RGB565`, `XX_FRAG_MEDIUMP`, `XX_NO_DISCARD`, `XX_INVALIDATE_FB`, `XX_VATTR_CACHE`, `XX_UNIFORM_CACHE`,
  `XX_TEXTURE_WORKER`, `XX_DISABLE_BLOOM` (2-instruction patch in the game); GPU max 520 MHz only during the session (`compat/r36s-gpu-session.sh`).
- NVN runtime (Animal Well, measured by them on a Mali-450): **clear-only** passes deferred until the texture is read (31 per frame = 25 ms);
  fluid and bloom Jacobi iterations can be cut; effects at half rate; presentation by copy on fbdev when `eglSwapBuffers` waits for vsync.
  Ideas applicable to any NVN replay with many small passes, including on Vulkan.

## Useful launcher patterns on dArkOS

- `flock` on `reports/session.lock` against a double instance; CPU, GPU (`ff400000.gpu`) and DMC governors on `performance` only if available,
  restored in the `trap`.
- On-console preparer: standalone Python 3.12 + aarch64 `cryptography`/`lz4` wheels with its own `ld-linux` (`--library-path`); checks the hash of
  each module; resumable 8 MiB blocks; progress bar in C reading a state file; SELECT+START cancels.
- `native-graphics.sh`: on the RK3326 without X/Wayland, points `libEGL`/`libGLESv2`/`libgbm` at the installed aarch64 `libMali.so` through links in `/tmp`.
- `romfs-prefetch.txt`: list of RomFS ranges to preload.

## For our Switch ports

- Animal Well: see the proposal in section 8 of the study (clear-only passes first).
- Reusing code copies the GPL3 into our binary; ideas, no.

Related: [switch-nso-native](switch-nso-native.md), [mali-nulldescriptor-texturesize](mali-nulldescriptor-texturesize.md).
