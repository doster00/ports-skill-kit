# Vulkan on the Mali-G31: what the driver lacks and traps that take the device down

- **Scope:** measured by NextOS on an Amlogic S4 TV box (Mali-G31 MP1, proprietary driver r37p0, Vulkan 1.2.200),
  Xbox 360, Switch and Android ports. On our R36S (G31 MP2, dArkOS) `vulkaninfo` gives Vulkan 1.0.108, another driver
  version. Check each item with a probe before using it.
- **Absent on the S4:** `VK_EXT_descriptor_indexing` (so no bindless), `VK_KHR_push_descriptor`,
  `VK_KHR_display_swapchain`, `shaderInt64`, BC/DXT textures (convert on the CPU), `multiDrawIndirect`, `dualSrcBlend`,
  `depthClamp`. At most 4 bound descriptor sets. **Present:** ETC2/ASTC, geometry/tessellation, RGBA16F
  with blend, timeline semaphore, sync2, buffer_device_address, dma_buf. Extension names found inside the driver
  binary mislead: only a runtime probe counts. Also check the game's own SPIR-V (in Sonic, the claim
  "descriptor_indexing is optional" was wrong).
- **Presentation:** the driver's WSI lists the screen but does not create the surface. The path that worked: buffer in the graphics
  heap (`/dev/dma_heap/heap-gfx`), `drmPrimeFDToHandle` + `AddFB2`, import into Vulkan as a linear dma-buf and show
  with `drmModeSetPlane` (60 fps, swap of ~12.6 ms). Our dArkOS equivalent: `vulkan-wsi-dsi.md`.
- **Serious traps (theirs):**
  - PRIME-exporting a DRM "dumb" buffer causes a kernel panic on release, and the card needs repair. Run
    `sync` before testing video.
  - Reading GPU memory of another process, in an already unmapped region, took the device down and corrupted the card.
  - Reading the driver's whole debug folder hangs the read: read only the files by name.
- **Performance:**
  - "JIT alloc softjob failed" and the GPU is lost on load: the driver reserves a 1 GB JIT zone and each in-flight pass takes
    ~48 MB. A preload asking for 4 GB went from 15 → 18 fps (Ender Lilies). Without it: submit and wait every few passes.
  - Command ring in memory without CPU cache, with a copy back of ~10 MB per frame: persistent shadow buffers,
    18 → 36 fps.
  - Persistent per-material descriptor sets (they were rebuilt every frame): render 42 → 25 ms.
  - Half precision made 842 of 1,096 shaders worse. Reducing registers via `malioc` did not pay off.
- **Image:**
  - Texture sampling inside an `if` gave a black screen in post-processing (RDR Android).
  - DXC renumbers locations when removing vertex shader outputs: pin with `[[vk::location(N)]]`.
  - An integer attribute read as float blows up the quads.
  - Depth smaller than color makes the GPU fail on the read: limit the framebuffer and the crop to the smallest attachment.
  - Reserve the console arena before bringing Vulkan up.
- **Limits:** it is another driver version and another board. Our RDR on the G52 stopped at `descriptorIndexing=false`
  (`vulkan-descriptor-indexing.md`). On the S4, the RDR that ran is the Android version, with 40 ms of GPU wait.
- **Source:** `../ref/nextos-guia-xbox.md` ch. 1.5 (Vulkan), 7.3, 7.4, 7.5, 7.6, 7.7, 8.6.

## On our R36S (dArkOS trixie, kernel 4.4, measured 2026-12-01)

- **System libmali** (`libmali-bifrost-g31-rxp0-gbm`, driver r13): Vulkan **1.0.108**, **no WSI extension** (neither
  `VK_KHR_surface` nor `VK_KHR_display`), no timestamps (`timestampValidBits=0`), no BC, SPIR-V 1.0 only. It works anyway:
  SPIR-V 1.3 downgraded to 1.0 (change the version, declare `SPV_KHR_storage_buffer_storage_class`/`SPV_KHR_shader_draw_parameters`,
  remove unused GroupNonUniform* capabilities) and presentation by reading the frame into a KMS dumb buffer with page flip.
  Implementation: Animal Well, `src/dmlinux/spv10.c`, `tools/spv10.py`, `front_linux.c` (DRM path).
- **malisx2** (github.com/bmdhacks/malisx2, MIT; Vulkan driver over Arm's kbase, Mesa's compiler, no libmali): the aarch64
  0.6.1 release runs on the R36S's G31 without installing anything (`VK_ICD_FILENAMES` pointing to its json). It gives Vulkan **1.1.368**,
  `VK_KHR_display` + swapchain, **64-bit timestamps** (per-pass profiling starts working) and BC. Log warning: kbase without sync files.
  It **did not speed up** Animal Well (GPU 125 ms vs. ~145 ms frame on libmali, same order); FP16 (`RelaxedPrecision`) changed nothing.
  Useful as a diagnostic driver and for programs that require Vulkan 1.1/WSI on the G31.
- The R36S's GPU comes capped at **400 MHz** (`/sys/class/devfreq/ff400000.gpu/max_freq`; up to 600 available). 600 MHz gave −18% in
  frame time, with the device already at 82 °C. Write the maximum only during the game and restore.
- Measured cost: a full-screen 320x180 quad with a shader translated from Maxwell (25-34 samples) = 8-22 ms; a trivial 1280x720 pass = 38 ms.
  On the G31 per-pixel cost dominates; reducing the resolution of large passes pays off, reducing small passes barely does.
