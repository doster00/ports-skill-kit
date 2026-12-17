# GPU at its limit with few draws: measure each draw's cost and lighten the game's own shader

Scope: Switch games with OpenGL/GLES on the NextOS/20XX runtime (GameMaker here) on the R36S (Mali-G31, 640x360).
Measured on Gunbrella, 2026-12-07. Project `<ports>/gunbrella`; record `experiments/2026-12-07-r36s-boot-e-gpu.md`.

## How to recognize it
- `XX_PROF=1`: high time in `fbo` (with CC's present thread) or in `swap` (without it). The driver is waiting for the GPU.
- The runtime's fill options (`XX_FRAG_MEDIUMP`, `XX_INVALIDATE_FB`, `XX_NO_DISCARD`, `XX_FBO_RGB565`) change nothing.
- Few draws per frame (~60) and *surfaces* the size of the game: the cost is in 1–3 draws with a heavy shader, not in the number of passes.
- The GPU devfreq `load` on this kernel showed 0% with the GPU saturated; do not trust it.

## Method (copy `src/cc/gb_diag.h` + 4 anchors of Gunbrella's `src/tools/build.py`)
- On a chosen frame (`GB_DIAG_FRAME`), do a timed `glFinish` **before each FBO bind and each draw**. The measured time belongs
  to what came before. Print the FBO, the target (`glGetFramebufferAttachmentParameteriv`), the program
  (`GL_CURRENT_PROGRAM`), the unit 0 texture with size/filter (`glGetTexLevelParameteriv`) and the vertices.
- Save the source of each program (`glGetAttachedShaders` + `glGetShaderSource`): it is the GLSL ES the driver compiles.
- GL functions missing from the link stubs: resolve through `eglGetProcAddress`.

## What showed up in Gunbrella and what worked
| Game shader | Cost | Adjustment in `glShaderSource` (`src/cc/gb_shaders.h`) | Result |
|---|---|---|---|
| palette swap: 32-read loop per pixel | ~20 ms | alpha 0 skips the loop (the output does not depend on it); reverse loop with `break` = same "last match" | **identical**, 2.7 ms |
| bloom: 24 iterations × 2 reads | ~36 ms | fewer samples (`Quality` 24 → 8) or black bloom (like 20XX's `XX_DISABLE_BLOOM`) | Q8: 13 ms, practically the same image |
| value-noise fog (full-screen quad, 1x1 texture) | ~27 ms | drop fine octaves and replace with the average (0.5 × weight) | 4 of 6 noises: title/game +~15% |

- **Did not pay off:** reusing repeated `noise()` calls (the Mali compiler already merges pure functions) and replacing the hash with
  `cos` by mul/fract. Before optimizing the math, confirm with per-draw time that it is the cost.
- Substitute only with a unique anchor, and restore the original text if any part fails. Keep the approximate version behind a variable;
  whatever is identical by construction can stay on.

## Heat on the R36S
- Idle, the R36S sits at 62–67 °C; with the GPU full it passes 80 °C in ~2 min. Then `port_clocks.py` (Infernax) backs off to 400 MHz.
  GPU 520 + CPU capped at 1008 MHz (21.5 fps) did not beat the system governors (21.9).
- Back-to-back measurements mislead: compare in equal long runs starting from the same temperature
  (`ports/gunbrella/scripts/matrix.sh`, temperature and GPU clock in `mem.log`).

## Other lessons from the same port
- NSZ with the PFS0 string table lacking a trailing `\0`: `nsz2nsp.py` and `swpkg.py` fixed (`tools/switch`).
- Controller Support applet **version 8** (`ZERO_CONTROLLER_SUPPORT_CONTRACT_REQUIRED detail=0x8`): same layout as 7.
- Code copied from another port with a fixed address of that port's main (`CC_STEPS` read `0xb1d010c`): grep `0x[0-9a-f]{6,}` in build.py before the 1st boot.
