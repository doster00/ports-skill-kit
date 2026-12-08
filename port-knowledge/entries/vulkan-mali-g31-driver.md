# Vulkan no Mali-G31: o que o driver não tem e armadilhas que derrubam o aparelho

- **Escopo:** medido pela NextOS num TV box Amlogic S4 (Mali-G31 MP1, driver proprietário r37p0, Vulkan 1.2.200),
  ports de Xbox 360, Switch e Android. No nosso R36S (G31 MP2, dArkOS) o `vulkaninfo` dá Vulkan 1.0.108, outra versão
  de driver. Confira cada item com uma sonda antes de usar.
- **Ausentes no S4:** `VK_EXT_descriptor_indexing` (portanto sem bindless), `VK_KHR_push_descriptor`,
  `VK_KHR_display_swapchain`, `shaderInt64`, texturas BC/DXT (converter na CPU), `multiDrawIndirect`, `dualSrcBlend`,
  `depthClamp`. No máximo 4 conjuntos de descritores ligados. **Presentes:** ETC2/ASTC, geometry/tessellation, RGBA16F
  com blend, timeline semaphore, sync2, buffer_device_address, dma_buf. Nomes de extensão encontrados dentro do binário
  do driver enganam: só vale a sonda em execução. Confira também os SPIR-V do próprio jogo (no Sonic, a afirmação
  "descriptor_indexing é opcional" estava errada).
- **Apresentação:** o WSI do driver lista a tela mas não cria a superfície. O caminho que funcionou: buffer no heap
  gráfico (`/dev/dma_heap/heap-gfx`), `drmPrimeFDToHandle` + `AddFB2`, importar no Vulkan como dma-buf linear e mostrar
  com `drmModeSetPlane` (60 fps, troca de ~12,6 ms). O nosso equivalente no dArkOS: `vulkan-wsi-dsi.md`.
- **Armadilhas graves (deles):**
  - Exportar por PRIME um buffer "dumb" do DRM causa pânico de kernel ao liberar, e o cartão precisa de reparo. Rode
    `sync` antes de testar vídeo.
  - Ler memória de GPU de outro processo, em região já desmapeada, derrubou o aparelho e corrompeu o cartão.
  - Ler a pasta de depuração do driver inteira trava a leitura: leia só os arquivos pelo nome.
- **Desempenho:**
  - "JIT alloc softjob failed" e a GPU se perde na carga: o driver reserva 1 GB de zona JIT e cada passe em voo pega
    ~48 MB. Um preload que pede 4 GB levou de 15 → 18 fps (Ender Lilies). Sem isso: enviar e esperar a cada poucos passes.
  - Anel de comandos em memória sem cache de CPU, com cópia de volta de ~10 MB por quadro: buffers-sombra persistentes,
    18 → 36 fps.
  - Conjuntos de descritores por material persistentes (eram refeitos todo quadro): render de 42 → 25 ms.
  - Meia precisão piorou 842 de 1.096 shaders. Reduzir registradores pelo `malioc` não rendeu.
- **Imagem:**
  - Amostragem de textura dentro de `if` deu tela preta no pós-processo (RDR Android).
  - O DXC renumera as locations ao tirar saídas do vertex shader: fixe com `[[vk::location(N)]]`.
  - Atributo inteiro lido como float explode os quads.
  - Profundidade menor que a cor faz a GPU falhar na leitura: limite framebuffer e recorte ao menor anexo.
  - Reserve a arena do console antes de subir o Vulkan.
- **Limites:** é outra versão de driver e outra placa. O nosso RDR no G52 parou em `descriptorIndexing=false`
  (`vulkan-descriptor-indexing.md`). No S4, o RDR que rodou é a versão Android, com 40 ms de espera pela GPU.
- **Fonte:** `../ref/nextos-guia-xbox.md` cap. 1.5 (Vulkan), 7.3, 7.4, 7.5, 7.6, 7.7, 8.6.

## No nosso R36S (dArkOS trixie, kernel 4.4, medido em 01/12/2026)

- **libmali do sistema** (`libmali-bifrost-g31-rxp0-gbm`, driver r13): Vulkan **1.0.108**, **nenhuma extensão de WSI** (nem
  `VK_KHR_surface`, nem `VK_KHR_display`), sem timestamps (`timestampValidBits=0`), sem BC, só SPIR-V 1.0. Funciona assim mesmo:
  SPIR-V 1.3 rebaixado para 1.0 (trocar a versão, declarar `SPV_KHR_storage_buffer_storage_class`/`SPV_KHR_shader_draw_parameters`,
  tirar capabilities GroupNonUniform* sem uso) e apresentação por leitura do quadro para dumb buffer do KMS com page flip.
  Implementação: Animal Well, `src/dmlinux/spv10.c`, `tools/spv10.py`, `front_linux.c` (caminho DRM).
- **malisx2** (github.com/bmdhacks/malisx2, MIT; driver Vulkan sobre o kbase da Arm, compilador do Mesa, sem libmali): a release
  0.6.1 aarch64 roda no G31 do R36S sem instalar nada (`VK_ICD_FILENAMES` apontando para o json dele). Dá Vulkan **1.1.368**,
  `VK_KHR_display` + swapchain, **timestamps de 64 bits** (perfil por passe passa a funcionar) e BC. Aviso no log: kbase sem sync files.
  **Não acelerou** o Animal Well (GPU 125 ms vs. ~145 ms de quadro na libmali, mesma ordem); FP16 (`RelaxedPrecision`) não mudou nada.
  Vale como driver de diagnóstico e para programas que exigem Vulkan 1.1/WSI no G31.
- A GPU do R36S vem limitada a **400 MHz** (`/sys/class/devfreq/ff400000.gpu/max_freq`; disponível até 600). 600 MHz deu −18% no
  tempo de quadro, com o aparelho já a 82 °C. Gravar o máximo só durante o jogo e restaurar.
- Custo medido: quad de tela cheia 320x180 com shader traduzido do Maxwell (25–34 amostras) = 8–22 ms; passe 1280x720 trivial = 38 ms.
  No G31 o custo por pixel domina; reduzir resolução de passes grandes rende, reduzir passes pequenos quase não.
