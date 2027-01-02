# Desktop OpenGL 3.3 → GLES 3.2 on Mali-G31 (Zelda3 HD-2D, R36S)

## Symptom
A native C/C++ game renders with desktop GL 3.3 core (48 shaders
`#version 330`, RGBA16F/RGBA32F FBOs, `glMultiDrawArrays`, `glDrawBuffer`)
and must run on RK3326/Mali-G31 (GLES 3.2, no FP32 render/blend).

## Cause
- GLES has no `glMultiDrawArrays`/`glDrawBuffer`; depth24 textures need
  `GL_UNSIGNED_INT`, not `GL_FLOAT`; `GL_R8` targets need `GL_RED` +
  `GL_UNSIGNED_BYTE` upload, not `GL_RGBA`/`GL_FLOAT`.
- RGBA32F is neither renderable nor filterable on Bifrost; RGBA16F is
  renderable only via `EXT_color_buffer_half_float` and blending needs
  `EXT_float_blend` (often absent). An Android fork requiring
  `EXT_color_buffer_float` does not transfer to G31.
- The base engine may already have an ES path but gate the fancy renderer
  behind `!opengl_es` (zelda3: `was_3d = !g_opengl_es && Draw3D(...)`).

## Fix
- Context ES 3.2 (indexed blend/color mask `glColorMaski`/`glEnablei` are
  core there). Convert shaders at runtime: `#version 330 core` →
  `#version 320 es` + `precision highp ...` + fix uniform initializers and
  int/float literal mixing (2 replaces in zelda3).
- Loop `glDrawArrays` instead of MultiDraw; `glDrawBuffers(1,&GL_NONE)`
  instead of `glDrawBuffer(GL_NONE)`.
- Make HDR target format env-selectable (`ZELDA3_HD2D_FORMAT=rgba8`) so the
  half-float go/no-go is an A/B on hardware without rebuild; downgrade
  RGBA32F→RGBA16F; upload half targets with `GL_HALF_FLOAT`.
- Reduced profile first: internal render 50%, shadow map 2048→1024,
  bloom/DOF/CRT/mirror off. Log renderer + `EXT_color_buffer_float` /
  `EXT_color_buffer_half_float` / `EXT_float_blend` at startup.
- Build without a sysroot: `zig cc -target aarch64-linux-gnu.2.30`
  (glibc ≤2.29 symbols), SDL2 headers from the Android tree, and a stub
  `libSDL2-2.0.so.0` generated from the SDL symbols actually referenced —
  runtime uses the firmware SDL2. `-mcpu=cortex_a35` (underscore for zig).

## Detect in another port
Grep for `glMultiDraw|glDrawBuffer\(|RGBA32F|DEPTH_COMPONENT.*GL_FLOAT`
and `#version 330`; check whether an Android GLES fork exists (shader
bridge reusable) but verify its extension requirements against the target
GPU before trusting it. Status 2027-01-01: host build + package done,
hardware validation pending (console off).
