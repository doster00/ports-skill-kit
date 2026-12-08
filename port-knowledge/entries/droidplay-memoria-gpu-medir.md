# DroidPlay (NVN→Vulkan) em console de pouca RAM: medir o que ocupa a GPU

Sintoma: OOM com RSS "pequeno" e `file-rss` ~400 MB no kill (memória do Mali conta como file-rss, não como anon/AnonPages).

- Total da GPU: `sudo cat /sys/kernel/debug/mali0/gpu_memory` (páginas) e `.../mali0/ctx/*/mem_profile` (blocos por tamanho).
- Por objeto: `ports/chained-echoes/src/vkmemlog/` gera uma `libvulkan.so` intermediária que registra `vkCreateImage/Buffer/AllocateMemory`.
  O host faz `dlopen("libvulkan.so")`, então `LD_PRELOAD` não pega: usar `LD_LIBRARY_PATH=<pasta da lib>`.
- Tipo de textura: patch `DM_CE_TEXSTAT=1` (`ports/chained-echoes/src/dmpatch/ce-patches.py`) — mostra formato NVN, conversão BC e flags.
- Captura de imagem no Vulkan: `DM_NVN_SHOT=<q1>,<q2>:<caminho %d.png>` (`DM_GPU_CAPTURE` é só Metal; `kmsgrab` falha no kernel 4.4 do R36S).
- Zram por sessão (`zram-control/hot_add`) ajuda o heap do guest, mas não a memória da GPU.
- O que não reduziu nada no Chained Echoes: `DM_OPMODE=0`, `DM_VK_IMAGE_BUDGET_MB` (texturas presas ao pool) e `DM_VK_STG_POOL=0`.
  Unity de pixel art: sprites RGBA8 sem compressão (não BC) dominam.
