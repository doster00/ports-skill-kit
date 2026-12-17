# VK_KHR_display on the RK3562: only one instance sees the screen

- Scope: RG43H, dArkOS 1.13, libmali g29p1 via `libvulkan_darkos.so`, 2026-12-01. Measured with
  `<ports>/animal-well/experiments/2026-12-01-vkdisplay/vkdisp2.c` and `vkdisp3.c`, ES stopped.
- With ES active, `vkGetPhysicalDeviceDisplayPropertiesKHR` returns 0 displays (ES owns the screen). With ES stopped: 1
  display "ARM vulkan DRM display" 1024x768 and 1 plane.
- **Only an instance created when no other instance is alive in the process sees the screen**, whether or not the other has
  `VK_KHR_display` (`vkdisp3.c`, 12-01: N alive with only `VK_KHR_surface` or no extensions → D sees 0; N destroyed
  before → D sees 1). One that is born seeing 0 keeps seeing 0 after the other dies. A running Xvfb does not interfere.
- Effect: in a process with several instances (Wine: wined3d "Damavand" lives the whole time, vkd3d, swapchain), no
  vkd3d instance sees the screen → `vkCreateWin32SurfaceKHR` -3 / black screen. Choosing which instance carries the extension
  is **not enough** (tried: `VKBRIDGE_DISPLAY=xlib`/`first`).
- Solution that worked: **one real shared instance**: the bridge creates the process's 1st instance with all the
  driver's extensions and the maximum version and returns the same handle to every `vkCreateInstance` (ref count in
  `vkDestroyInstance`). Animal Well's vkbridge, `VKBRIDGE_DISPLAY=shared`: display seen, surfaces and swapchains created.
- Other traps on the same path (Wine 9 + box64 + Xvfb + vkbridge):
  - winex11 does a direct `dlsym` of many `libvulkan.so.1` functions: the bridge must export all of them (generated forwards);
  - wined3d's Vulkan adapter requires `VK_EXT_vertex_attribute_divisor`, which the Mali lacks;
  - a program linked directly to the bridge recurses (the bridge's symbols take the place of the real loader's); under
    Wine/box64 it did not happen.
- Details: `<ports>/animal-well/STATUS.md`. Related: `vulkan-wsi-dsi.md`, `wine-on-darkos.md`.
