# Switch NVN on the R36S: NVN→GLES runtime (NextOS) vs DroidPlay NVN→Vulkan

Scope: Switch games with NVN (Unity, custom engines) on the R36S/RK3326 (Mali-G31, 1 GB). Measured/read on 2026-12-07.

## Infernax case (same game, same Switch v0 base)
| | Ours (`<ports>/infernax`) | Third-party package ("Port v2", revision of 2026-12-06) |
|---|---|---|
| Runtime | DroidPlay NVN→**Vulkan** (libmali r13, Vulkan 1.0) | `infernax-nx`: NVN→**GLES 3.2** (EGL/libGLESv2, glibc ≥ 2.27, no Vulkan) |
| Internal resolution | URP `m_RenderScale=0.75` of 1080p = 1440x810 | `ZERO_RENDER_SCALE=4`: targets at 1/4 → **480x270** (native pixel-art resolution), shaders fixed (`gl_FragCoord * zero_render_scale_xy`, `TextureSizeUnscale`) |
| Shaders | translated to SPIR-V at load time | 494 pre-translated, optimized GLSL ES embedded (`IX_SHADER_OPT`, `IX_SHADER_CACHE`) |
| Game-specific | nothing | `IX_SPRITE_BATCH` (merges sprites), ASTC handled (`IX_ASTC_*`), stable VBO cache, GL state tracked without `glGet`, GL on its own thread with asynchronous frame, depth discard on leaving each pass |
| Clocks | system governor (GPU 400–520 ondemand, DDR 528 ondemand) | `port_clocks.py`: **GPU 520 MHz and DDR 666 MHz fixed**, CPU performance, thermal backoff at 82 °C (DDR 84 °C), resumes below 78 °C after 45 s |
| Memory | firmware zram (511 MB) reached 485 MB | `memory-reserve.sh`: page-cluster 0, swappiness 100, min_free 16 MB, extra zram via `hot_add` up to ~1 GB logical, restores everything |
| Stated result | R36S ~15–16 fps in menus/startup | 56.2 fps average in a match **on the R36 Max 720x720**; R36S 640x480 "pending physical test" (not yet measured by us) |

Likely order of the gain: (1) 9x fewer pixels (480x270 vs 1440x810), (2) mature GLES on the Mali-G31 vs Vulkan from libmali r13 +
the DroidPlay replay layer (descriptors, pipelines, copies), (3) game-specific draw optimizations, (4) fixed GPU/DDR.

## What to apply to other ports
- **Internal resolution = native resolution of the content**; for pixel art, 1/4 of 1080p loses nothing.
- `port_clocks.py` (GPU 520, DDR 666, thermal guard) and `memory-reserve.sh` are generic (Infernax zip; see also
  [nextos-adapters-lessons.md](nextos-adapters-lessons.md)). Our equivalent script: `<ports>/torchlight2/scripts/r36s-clocks.sh`.
- For NVN on the R36S, the NVN→GLES route ([switch-native-recomp-portlandia.md](switch-native-recomp-portlandia.md)) tends to render much
  more than DroidPlay/Vulkan; DroidPlay stays for the RG43H (Mali-G52) or when there is no GLES runtime.
- The third-party package ships prepared game data: study only, never redistribute.
