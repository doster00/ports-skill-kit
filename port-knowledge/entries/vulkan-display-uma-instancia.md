# VK_KHR_display no RK3562: só uma instância enxerga a tela

- Escopo: RG43H, dArkOS 1.13, libmali g29p1 via `libvulkan_darkos.so`, 01/12/2026. Medido com
  `<ports>/animal-well/experiments/2026-12-01-vkdisplay/vkdisp2.c` e `vkdisp3.c`, ES parado.
- Com o ES ativo, `vkGetPhysicalDeviceDisplayPropertiesKHR` devolve 0 displays (o ES é dono da tela). Com o ES parado: 1
  display "ARM vulkan DRM display" 1024x768 e 1 plano.
- **Só vê a tela uma instância criada quando nenhuma outra instância está viva no processo** — tenha a outra
  `VK_KHR_display` ou não (`vkdisp3.c`, 01/12: N só com `VK_KHR_surface` ou sem extensões viva → D vê 0; N destruída
  antes → D vê 1). Quem nasce vendo 0 continua vendo 0 depois que a outra morre. Xvfb rodando não interfere.
- Efeito: num processo com várias instâncias (Wine: wined3d "Damavand" vive o tempo todo, vkd3d, swapchain), nenhuma
  instância do vkd3d vê a tela → `vkCreateWin32SurfaceKHR` -3 / tela preta. Escolher qual instância leva a extensão
  **não basta** (tentado: `VKBRIDGE_DISPLAY=xlib`/`first`).
- Solução que funcionou: **uma instância real compartilhada** — a ponte cria a 1ª instância do processo com todas as
  extensões do driver e a versão máxima e devolve o mesmo handle a todo `vkCreateInstance` (contagem de refs no
  `vkDestroyInstance`). vkbridge do Animal Well, `VKBRIDGE_DISPLAY=shared`: display visto, superfícies e swapchains criados.
- Outras armadilhas do mesmo caminho (Wine 9 + box64 + Xvfb + vkbridge):
  - o winex11 faz `dlsym` direto de muitas funções da `libvulkan.so.1`: a ponte precisa exportar todas (repasses gerados);
  - o adaptador Vulkan do wined3d exige `VK_EXT_vertex_attribute_divisor`, que o Mali não tem;
  - um programa ligado direto à ponte entra em recursão (os símbolos da ponte tomam o lugar dos do loader real); sob o
    Wine/box64 não aconteceu.
- Detalhes: `<ports>/animal-well/STATUS.md`. Relacionadas: `vulkan-wsi-dsi.md`, `wine-no-darkos.md`.
