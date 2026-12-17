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
- Textura gigante: o log `[vk] large image ser=N WxH` dá o tamanho; o nome sai procurando `Texture2D` desse tamanho nos bundles com UnityPy
  (Minishoot: `sactx-…-MapDeco`, atlas BC3 Crunch que vira RGBA8 = 4×). `DM_TEX_HALF_MIN=<texels> DM_TEX_SHIFT=1` reduz de verdade a imagem
  na GPU (também nas BC convertidas, `conv=3`). Compare `image memory` do host com `mali0/gpu_memory`: no Minishoot (15/12) eram 282 MB
  contra ~900 MB — mas esse contador do host **subestima**: com o vkmemlog v2 as imagens eram 540 MB no jogo. `DM_VK_IMAGE_BUDGET_MB` não despeja imagens do pool lidas por ID (OOM mais cedo).
- **vkmemlog v2** (`tools/gpu/vkmemlog`, 15/12/2026): resumo `[vkml] sum` a cada `VKML_SUM_S` s com a memória viva por destino do bind
  (img1/imgN/buf por uso/unbound) e as maiores alocações com chamador `exe+offset` (`aarch64-linux-gnu-addr2line -f -e <host não-stripped>`).
  No DroidPlay: `ar_alloc` = arena (blocos de 16 MB que nunca voltam), `stg_new` = pool de staging (até 128 MB; `DM_VK_STG_POOL=0` desliga),
  `gc_alloc` = geocache, `img_mem` = imagens. Minishoot: atlas BC de 2048² viram RGBA8 de 16 MB; `DM_TEX_HALF_MIN=4194304 DM_TEX_SHIFT=1`
  tirou o OOM do New Game (pico 805 → 544 MB) sem defeito visível a 960x540.
- **Script de teste com `perfoc on` precisa de `perfoc off` + `perfnorm` na saída** (trap e, no lançador por systemd-run, `ExecStopPost`):
  sem isso o RG43H fica no ES com CPU fixa em 2 GHz e limites térmicos 83/93 °C (chegou a 88 °C).
- **Arena do DroidPlay** (`ar_alloc`): cada chunk guarda ao menos um bloco de 16 MB para sempre (8 chunks = 128 MB). Patch
  `ports/minishootadventure/src/host-patches/arena-idle-trim.diff`: `DM_VK_ARENA_BLOCK_KB=4096 DM_VK_ARENA_IDLE=300` → 64 MB de buffers em vez de 160,
  sem perda de fps (Minishoot, RG43H). Só o IDLE não basta: o bloco que fica é o de 16 MB.
- `inject.py` com o front do DroidPlay Linux: "a" (BTN_SOUTH) é o **B** do Switch; para confirmar menus use "b" (BTN_EAST).
- Calor no RG43H: teto `scaling_max_freq=1608000` + GPU `max_freq=700000000` (restaurar 2016000/900000000 na saída) deixou um jogo de
  30 fps a 74–78 °C em vez de 82 °C sem teto e 88 °C com perfoc.
