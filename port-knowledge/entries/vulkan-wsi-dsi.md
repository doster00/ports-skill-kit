# Vulkan on dArkOS: surface fails, black screen or SURFACE_LOST

- Scope: libmali g29p1 (RK3562) and G31 (R36S, Vulkan 1.1), Hades (hdloader) and NSMBW (vkbridge) loaders, Nov 2026.
- Symptoms and causes:
  - `SDL_Vulkan_CreateSurface` fails ("couldn't find a predefined mode") on another dArkOS version → black screen.
    Hades fix: test the surface at startup and fall back to `wsi=fake` (render into an image, GPU→host copy, display via GLES2 through SDL).
    Cost measured on the RG52: 40 → 37-38 fps.
  - `VK_ERROR_SURFACE_LOST` every frame on the RG43 (panel without a rotation layer): the swapchain must be the screen size;
    internal scaling (e.g. 80%) only through the fake/blit path.
  - Without a window WSI: `VK_KHR_display` (plane surface) works on the RK3562; NSMBW uses a thin `libvulkan.so.1` that converts an Xlib surface into a display plane.
- A saved pipeline cache hung Hades before the 1st frame on the R36S (cause not found): deleted at startup in wsi=fake.
- Hard limit: descriptor indexing absent (`vulkan-descriptor-indexing.md`).
- Source: `<ports>/hades-port/src` (vk_bridge.cpp, vk_fake.inc), `<ports>/nsmbw-recomp/rg43h/vkbridge.c`.

**Plume/reNut and WSI on the RG43H Pro (2026-12-10).** With EmulationStation stopped, the Plume instance created by the game itself opened `VK_KHR_display` plane 0 and created the 1024×768 swapchain. The same driver accepted a statically validated SPIR-V presentation pipeline, with a fixed set of bindings for texture, sampler and LUT. The test validates pipeline and swapchain creation; an image requires submission and framebuffer evidence. Plume's factory was adjusted to return null when `vkCreatePipelineLayout`, `vkCreateShaderModule` or `vkCreateGraphicsPipelines` leave the Vulkan handle null. Script and cases in `<ports>/witcher2/experiments/2026-12-10-rg43h-vulkan-display.md`.

**Waiting after stopping EmulationStation.** On the RG43H Pro with Plume `45bec484`, starting the game right after the service stopped made `vkCreateDisplayPlaneSurfaceKHR` return `-3`. A second round with a 5 s wait, same executable and plane, opened the 1024×768 swapchain. The script `<ports>/witcher2/scripts/boot-vulkan-rg43h.sh` includes that wait. [Evidence](../../../ports/witcher2/experiments/2026-12-10-rg43h-xenos-spirv.md).
