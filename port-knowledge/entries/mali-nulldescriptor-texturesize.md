# libmali g29p1 derruba o processo ao criar pipeline com textureSize e nullDescriptor

- Escopo observado: RG43H Pro (RK3562, Mali-G52), libmali `g29p1` (Vulkan 1.3.303), dArkOS 1.13, 01/12/2026, host do DroidPlay Core portado
  para Linux (Animal Well de Switch). Outros drivers Mali/versões não testados.
- Como reconhecer: SIGSEGV com endereço baixo (0x44) dentro de `libmali.so` durante `vkCreateGraphicsPipelines`; só nos pipelines cujo fragment shader
  usa `textureSize` (`OpImage` + `OpImageQuerySizeLod` num sampler combinado); os demais compilam.
- Causa: o dispositivo criado com `VK_EXT_robustness2` e `nullDescriptor = VK_TRUE`. O mesmo par de shaders compila num dispositivo sem esse recurso.
- Teste que distingue: (1) despejar o módulo que o driver recebe e criar o pipeline fora do app (reprodutor `ports/animal-well/src/dmlinux/tools/vkpipe.c`,
  dispositivo "limpo") — compila; (2) no app, desligar só o `nullDescriptor` — some a queda. Descartados no caso: filtro bilinear emulado, função auxiliar
  (inline), SPIR-V inválido (`spirv-val` ok).
- Correção: não ativar `nullDescriptor` no Mali-G52 (DroidPlay: `DM_VK_POOL=0`, que também desliga o pool de texturas por ID, já inútil sem descriptor
  indexing). Se o app depende de descritor nulo, use descritores "dummy" válidos.
- Fonte: `<ports>/animal-well/experiments/2026-12-01-droidplay-linux.md` (seção "Imagem no RG43H").
