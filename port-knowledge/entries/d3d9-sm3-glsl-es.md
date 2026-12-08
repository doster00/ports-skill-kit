# Shaders D3D9 (SM1–3) → GLSL ES 3.1 com dxbc-spirv + SPIRV-Cross

Escopo: jogo D3D9 levado para GLES (recompilação estática ou d3d9 próprio), shaders convertidos offline no PC.
Medido em 02/12/2026 no `re1-hd` (3.152 shaders): 3.150 validam em ES 3.1 e 2 em ES 3.2. Código: `<ports>/re1-hd/src/gfx/sm3gles.cpp`.

## Cadeia
bytecode SM3 → `dxbc_spv::sm3::Converter` → `ir::legalizeIr` + `LowerIoPass` (built-ins legados → CBV) → `SpirvBuilder`
→ `spirv_cross::CompilerGLSL` (`es=true`, `version=310`, `vulkan_semantics=false`) → `glslangValidator`.
`libdxbc_spv.a` compila sem meson: os `.cpp` de `ir/`, `ir/passes/`, `util/`, `sm3/`, `spirv/` com
`-DDXBC_SPV_ENABLE_SM3 -DDXBC_SPV_ENABLE_SPIRV`.

## O que o GLSL não-Vulkan recusa e como contornar (em ordem de aparição)
1. `GL_EXT_buffer_reference`: o builder sempre declara `AddressingModelPhysicalStorageBuffer64`. Sem ponteiro físico no
   shader (SM3 não tem), trocar no SPIR-V por `Logical` e tirar a capability 5347.
2. "Buffer block cannot be expressed as std140": layouts legados compactos (clip planes com `vec4` em 4, 20…; array de
   sampler state com stride 28). Refazer `Offset`/`ArrayStride` dos blocos em std140 e empacotar assim no runtime.
3. `GL_ARB_enhanced_layouts`: decoração `Component 0` nas entradas/saídas — remover (é o padrão).
4. `GL_EXT_demote_to_helper_invocation`: `OpDemoteToHelperInvocation` → `OpKill` (= `discard`), descartando o resto do bloco.
5. FP16 sem extensão: `CompileOptions::min16Options.enableFloat16 = enableInt16 = false`.
6. Mesmo sampler com e sem comparação (shadow decidido em runtime por `use_dref`): GLSL quer `sampler2D` **ou**
   `sampler2DShadow`. Copiar a variável do sampler para as amostragens dref → dois combinados (ex. binding s e s+32).
   Efeito colateral: cada registro vira 2 samplers (até 20 num shader) — conferir `GL_MAX_TEXTURE_IMAGE_UNITS` no aparelho.
7. `gl_ClipDistance` (planos do usuário): ES precisa de `GL_EXT_clip_cull_distance`; deixar opcional por macro.
Também: `build_dummy_sampler_for_combined_images` (textureSize sem sampler) gera 2º combinado da mesma imagem → mesmo binding,
outro nome; `textureLod` em `samplerCubeShadow` só valida em ES 3.2 (`GL_EXT_texture_shadow_lod`).

## Custo
Conversão 57 s e glslang 238 s para 3.152 shaders (WSL, 2 processos). O GLSL sai grande (~18 KB por shader, caminhos
dinâmicos dref/gather/proj): compilar sob demanda no aparelho e guardar o binário (ver [cache de shaders](mali-cache-shaders-blob.md)).
