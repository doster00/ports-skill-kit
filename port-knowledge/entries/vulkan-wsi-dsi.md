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
