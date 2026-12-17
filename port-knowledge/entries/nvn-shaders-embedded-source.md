# NVN shaders: the `.NVN`/GLSLC often keeps the original GLSL source; generate GLSL ES from it instead of translating SASS

- **Observed scope:** Torchlight II Switch (NVN SDK 8.2, Ogre 1.7, `PROGRAMS/*.NVN`) on the R36S (Mali-G31 r13p0, GLES 3.2),
  NextOS/T2 loader (GPL3 source of 20XX). 2026-12-07. Port `<ports>/torchlight2-nx`, phase C.
- **How to recognize:** the shader file starts with the GLSLC magic `0x19866891` and has readable text. Look for
  `#MSDB: (…:SOURCE_FILE)"` and `INCLUDED_FILE` (full source and includes, with C escapes), `!!NVvp5.0`/`!!NVfp5.0`
  (NV_gpu_program5 assembly with `#var name : $vin.ATTRn` and `buffer[b][offset]`) and `!!SPA` (Maxwell). Quick list:
  `python -I <ports>/torchlight2-nx/scripts/nvn_extract_src.py <folder> <output>`.
- **Recipe (scripts ready in the port):**
  1. `scripts/nvn_glslc_to_gles.py <.NVN folder> <GLES include> <original include name> <output .h> --fixups <file>`:
     swaps the game's platform include (in TL2, `Include_Switch.console`, GLSL 430) for an equivalent GLSL ES one
     (`src/tl2/shaders/Include_Switch_gles.console`), preprocesses with `cpp -P -undef` in WSL (the macros' `##` disappears),
     validates each stage and each linked VS/PS pair with `glslangValidator -l` and writes the catalog in the T2 contract
     (`nvn_shader_sources[]` + `nvn_megaman_shader_bindings[]`).
  2. Runtime identity = sha256 of the control + sha256 of the code, equal to the file bytes: GPU_CODE section
     (header at 0x90 = section size/offset; at 0xc0 = relative control, control size, code size, relative code).
     Control 0x850 in SDK 8.x; `+0x20` = control size, `+0x704` = code size.
  3. Attributes: GLSLC picks `ATTRn` on its own (in TL2, in **alphabetical** order of the name) and the engine uses reflection; use
     the `#var` locations with `glBindAttribLocation`. Varyings: same name in both stages (`v_<semantic>`).
  4. Constants: keep the `std140` blocks (layout identical to NVN) and, before the draw, copy the range the game bound
     in `BindUniformBuffer(s)` at the same index into a UBO (`src/tl2/tl2_ubo.h`, reflection through `glGetActiveUniformBlockiv`).
     T2's uniform-by-uniform path has no `ivec4`/struct/array, and Ogre's FFP uses all of them.
  5. GLSL 430→ES: only implicit int→float conversions (`max(0,…)`, `x * 2`, `1-a`, `> 0`) and `;;` after a macro.
     glslang stops at the first error per file: iterate with the fix list (`src/tl2/shaders/fixups.py`).
- **Pitfalls measured in the same port (apply to other NVN games on T2):**
  - Texture handle built by the game itself in the real NVN format (`texture` bits 0–19, `sampler` 20–31, high word
    0), rather than by T2's `GetTextureHandle` (`texture | sampler<<32`): `NVN_RENDER_DESCRIPTOR_INVALID` with
    detail ≥ 0x100000. Normalize when storing the BindTexture (patch 27 in `scripts/patch_stage.py`).
  - **Red becomes blue:** RGBA8 + swizzle `4,3,2,5` (BGRA) in the TextureBuilder. T2's block-linear decode
    (`megaman_blocklinear_rgba8_decode`) does not apply the swizzle; the other paths do. Fix: `src/tl2/tl2_swizzle.h`
    after each block-linear decode (patch 29). Diagnosis: print swizzle/layout per texture (patch 28).
  - GLES 3 already limits mips through `GL_TEXTURE_MAX_LEVEL`; T2's `ZERO_MIP_WRAPPER_DISABLED_PARTIAL` stop is a false alarm there.
  - Zero/ZX's R8 wrapper only rewrites `#version 100`; with GLSL ES 3 turn it off (`zero_r8_wrapper=0`).
- **Limits:** files with an encrypted container on disk (in TL2, POST* and `skin*_c`) have no known offline hash;
  some still have the source in the clear (POSTFXAAVS, POSTUPSAMPLEADDPS): generate the GLSL and match by the hash the pending item prints
  at runtime. Compute (`skin*_c`) has no path in T2. Shaders without `#MSDB` (compiled without debug) fall back to the
  old route (identity + hand-written GLSL, or NVasm translation, which is far simpler than SASS).
- **Result:** 53 programs generated and validated offline; on the R36S the title screen after startup comes out with the right image and colors
  on readback (probe c4, `captures/frames/c4-frame960.png`), 1,442 frames in 120 s without a stall.
- **Support tools:** `scripts/ppm2png.py` (T2 `nvn-frame-ppm-*.bin.gz` dump → PNG, no PIL); WSL commands
  always through a `.sh` file (the generator already does this; see [Windows/WSL pitfalls](windows-wsl-pitfalls.md)).
- **Source:** `<ports>/torchlight2-nx/STATUS.md` (phase C), logs `captures/logs/c1..c4.log`.
