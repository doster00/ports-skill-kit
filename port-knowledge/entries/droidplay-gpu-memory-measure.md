# DroidPlay (NVN→Vulkan) on a low-RAM console: measuring what occupies the GPU

Symptom: OOM with a "small" RSS and `file-rss` ~400 MB at the kill (Mali memory counts as file-rss, not anon/AnonPages).

- Total GPU memory: `sudo cat /sys/kernel/debug/mali0/gpu_memory` (pages) and `.../mali0/ctx/*/mem_profile` (blocks by size).
- Per object: `ports/chained-echoes/src/vkmemlog/` produces an intermediate `libvulkan.so` that records `vkCreateImage/Buffer/AllocateMemory`.
  The host does `dlopen("libvulkan.so")`, so `LD_PRELOAD` does not catch it: use `LD_LIBRARY_PATH=<lib folder>`.
- Texture type: patch `DM_CE_TEXSTAT=1` (`ports/chained-echoes/src/dmpatch/ce-patches.py`) — shows the NVN format, BC conversion and flags.
- Image capture on Vulkan: `DM_NVN_SHOT=<q1>,<q2>:<path %d.png>` (`DM_GPU_CAPTURE` is Metal only; `kmsgrab` fails on the R36S's 4.4 kernel).
- Per-session zram (`zram-control/hot_add`) helps the guest heap but not GPU memory.
- What reduced nothing in Chained Echoes: `DM_OPMODE=0`, `DM_VK_IMAGE_BUDGET_MB` (textures pinned to the pool) and `DM_VK_STG_POOL=0`.
  Pixel-art Unity: uncompressed RGBA8 sprites (not BC) dominate.
- Giant texture: the log `[vk] large image ser=N WxH` gives the size; the name comes from searching for a `Texture2D` of that size in the bundles with UnityPy
  (Minishoot: `sactx-…-MapDeco`, a BC3 Crunch atlas that becomes RGBA8 = 4×). `DM_TEX_HALF_MIN=<texels> DM_TEX_SHIFT=1` really reduces the image
  on the GPU (also on converted BC, `conv=3`). Compare the host's `image memory` with `mali0/gpu_memory`: on Minishoot (2026-12-15) it was 282 MB
  against ~900 MB — but that host counter **underestimates**: with vkmemlog v2 the images were 540 MB in game. `DM_VK_IMAGE_BUDGET_MB` does not evict pool images read by ID (earlier OOM).
- **vkmemlog v2** (`tools/gpu/vkmemlog`, 2026-12-15): a `[vkml] sum` summary every `VKML_SUM_S` s with live memory by bind destination
  (img1/imgN/buf by usage/unbound) and the largest allocations with the caller as `exe+offset` (`aarch64-linux-gnu-addr2line -f -e <unstripped host>`).
  In DroidPlay: `ar_alloc` = arena (16 MB blocks that never return), `stg_new` = staging pool (up to 128 MB; `DM_VK_STG_POOL=0` turns it off),
  `gc_alloc` = geocache, `img_mem` = images. Minishoot: 2048² BC atlases become 16 MB RGBA8; `DM_TEX_HALF_MIN=4194304 DM_TEX_SHIFT=1`
  removed the New Game OOM (peak 805 → 544 MB) with no visible defect at 960x540.
- **A test script with `perfoc on` needs `perfoc off` + `perfnorm` on exit** (trap and, in a systemd-run launcher, `ExecStopPost`):
  without it the RG43H stays in ES with the CPU fixed at 2 GHz and thermal limits 83/93 °C (it reached 88 °C).
- **DroidPlay arena** (`ar_alloc`): each chunk keeps at least one 16 MB block forever (8 chunks = 128 MB). Patch
  `ports/minishootadventure/src/host-patches/arena-idle-trim.diff`: `DM_VK_ARENA_BLOCK_KB=4096 DM_VK_ARENA_IDLE=300` → 64 MB of buffers instead of 160,
  with no fps loss (Minishoot, RG43H). IDLE alone is not enough: the block that stays is the 16 MB one.
- `inject.py` with the DroidPlay Linux front: "a" (BTN_SOUTH) is the Switch **B**; to confirm menus use "b" (BTN_EAST).
- Heat on the RG43H: cap `scaling_max_freq=1608000` + GPU `max_freq=700000000` (restore 2016000/900000000 on exit) kept a
  30 fps game at 74–78 °C instead of 82 °C with no cap and 88 °C with perfoc.
