# D3D9 (SM1–3) shaders → GLSL ES 3.1 with dxbc-spirv + SPIRV-Cross

Scope: a D3D9 game taken to GLES (static recompilation or own d3d9), shaders converted offline on the PC.
Measured 2026-12-02 on `re1-hd` (3,152 shaders): 3,150 validate in ES 3.1 and 2 in ES 3.2. Code: `<ports>/re1-hd/src/gfx/sm3gles.cpp`.

## Chain
SM3 bytecode → `dxbc_spv::sm3::Converter` → `ir::legalizeIr` + `LowerIoPass` (legacy built-ins → CBV) → `SpirvBuilder`
→ `spirv_cross::CompilerGLSL` (`es=true`, `version=310`, `vulkan_semantics=false`) → `glslangValidator`.
`libdxbc_spv.a` builds without meson: the `.cpp` files of `ir/`, `ir/passes/`, `util/`, `sm3/`, `spirv/` with
`-DDXBC_SPV_ENABLE_SM3 -DDXBC_SPV_ENABLE_SPIRV`.

## What non-Vulkan GLSL rejects and how to work around it (in order of appearance)
1. `GL_EXT_buffer_reference`: the builder always declares `AddressingModelPhysicalStorageBuffer64`. With no physical pointer in the
   shader (SM3 has none), switch it to `Logical` in the SPIR-V and drop capability 5347.
2. "Buffer block cannot be expressed as std140": compact legacy layouts (clip planes with `vec4` at 4, 20…; sampler state array with
   stride 28). Redo the blocks' `Offset`/`ArrayStride` in std140 and pack that way at runtime.
3. `GL_ARB_enhanced_layouts`: `Component 0` decoration on inputs/outputs — remove it (it is the default).
4. `GL_EXT_demote_to_helper_invocation`: `OpDemoteToHelperInvocation` → `OpKill` (= `discard`), dropping the rest of the block.
5. FP16 without the extension: `CompileOptions::min16Options.enableFloat16 = enableInt16 = false`.
6. The same sampler with and without comparison (shadow decided at runtime by `use_dref`): GLSL wants `sampler2D` **or**
   `sampler2DShadow`. Copy the sampler variable for the dref samples → two combined samplers (e.g. binding s and s+32).
   Side effect: each register becomes 2 samplers (up to 20 in a shader) — check `GL_MAX_TEXTURE_IMAGE_UNITS` on the device.
7. `gl_ClipDistance` (user planes): ES needs `GL_EXT_clip_cull_distance`; make it optional via a macro.
Also: `build_dummy_sampler_for_combined_images` (textureSize without a sampler) generates a 2nd combined sampler of the same image → same binding,
different name; `textureLod` on `samplerCubeShadow` only validates in ES 3.2 (`GL_EXT_texture_shadow_lod`).

## Cost
Conversion 57 s and glslang 238 s for 3,152 shaders (WSL, 2 processes). The GLSL comes out large (~18 KB per shader, dynamic
dref/gather/proj paths): compile on demand on the device and store the binary (see [shader cache](mali-shader-cache-blob.md)).
