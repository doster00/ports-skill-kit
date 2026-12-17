# Vulkan no dArkOS: superfície falha, tela preta ou SURFACE_LOST

- Escopo: libmali g29p1 (RK3562) e G31 (R36S, Vulkan 1.1), loaders Hades (hdloader) e NSMBW (vkbridge), nov/2026.
- Sintomas e causas:
  - `SDL_Vulkan_CreateSurface` falha ("couldn't find a predefined mode") em outra versão do dArkOS → tela preta.
    Correção do Hades: testar a superfície no início e cair para `wsi=fake` (render em imagem, cópia GPU→host, exibição GLES2 por SDL).
    Custo medido no RG52: 40 → 37–38 fps.
  - `VK_ERROR_SURFACE_LOST` a cada quadro no RG43 (painel sem camada de rotação): a swapchain precisa ter o tamanho da tela;
    escala interna (ex.: 80%) só pelo caminho fake/blit.
  - Sem WSI de janela: `VK_KHR_display` (plane surface) funciona no RK3562; NSMBW usa uma `libvulkan.so.1` fina que converte superfície Xlib em display plane.
- Cache de pipelines salvo travou o Hades antes do 1º quadro no R36S (causa não achada): apagado no início em wsi=fake.
- Limite duro: descriptor indexing ausente (`vulkan-descriptor-indexing.md`).
- Fonte: `<ports>/hades-port/src` (vk_bridge.cpp, vk_fake.inc), `<ports>/nsmbw-recomp/rg43h/vkbridge.c`.

**Plume/reNut e WSI no RG43H Pro (10/12/2026).** Com o EmulationStation parado, a instância do Plume criada pelo próprio jogo abriu o plano 0 de `VK_KHR_display` e criou a swapchain 1024×768. O mesmo driver aceitou um pipeline de apresentação SPIR-V validado estaticamente, com um conjunto de bindings fixos para textura, sampler e LUT. O teste valida a criação do pipeline e da swapchain; imagem requer submissão e evidência do framebuffer. A fábrica do Plume foi ajustada para devolver nulo quando `vkCreatePipelineLayout`, `vkCreateShaderModule` ou `vkCreateGraphicsPipelines` deixam o handle Vulkan nulo. Roteiro e casos em `<ports>/witcher2/experiments/2026-12-10-rg43h-vulkan-display.md`.

**Espera após parar o EmulationStation.** No RG43H Pro com Plume `45bec484`, iniciar o jogo logo após o serviço parar resultou em `vkCreateDisplayPlaneSurfaceKHR` retornando `-3`. Uma segunda rodada com 5 s de espera, mesmo executável e plano, abriu a swapchain de 1024×768. O roteiro `<ports>/witcher2/scripts/boot-vulkan-rg43h.sh` inclui essa espera. [Evidência](../../../ports/witcher2/experiments/2026-12-10-rg43h-xenos-spirv.md).
