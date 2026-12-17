# libmali g29p1 crashes the process when creating a pipeline with textureSize and nullDescriptor

- Observed scope: RG43H Pro (RK3562, Mali-G52), libmali `g29p1` (Vulkan 1.3.303), dArkOS 1.13, 2026-12-01, DroidPlay Core host ported
  to Linux (Animal Well from Switch). Other Mali drivers/versions not tested.
- How to recognize: SIGSEGV with a low address (0x44) inside `libmali.so` during `vkCreateGraphicsPipelines`; only for pipelines whose fragment shader
  uses `textureSize` (`OpImage` + `OpImageQuerySizeLod` on a combined sampler); the others compile.
- Cause: the device was created with `VK_EXT_robustness2` and `nullDescriptor = VK_TRUE`. The same shader pair compiles on a device without that feature.
- Discriminating test: (1) dump the module the driver receives and create the pipeline outside the app (reproducer `ports/animal-well/src/dmlinux/tools/vkpipe.c`,
  "clean" device): it compiles; (2) in the app, turn off only `nullDescriptor`: the crash goes away. Ruled out here: emulated bilinear filter, helper function
  (inline), invalid SPIR-V (`spirv-val` ok).
- Fix: do not enable `nullDescriptor` on the Mali-G52 (DroidPlay: `DM_VK_POOL=0`, which also turns off the per-ID texture pool, already useless without descriptor
  indexing). If the app depends on null descriptors, use valid "dummy" descriptors.
- Source: `<ports>/animal-well/experiments/2026-12-01-droidplay-linux.md` (section "Imagem no RG43H").
