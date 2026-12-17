# Proporção do jogo e apresentação no VGX

No NSMBW do RG43H, `SCGetAspectRatio=1` e `aspect=16:9` indicavam que o jogo recebeu o modo widescreen. O blit final em `runtime/src/hle/gx_vgx/nsmbw_vgx.cpp` ainda ocupava os 1024×768 do painel. A implementação VGX de `AuroraSetViewportPolicy` era vazia.

Para validar uma mudança de proporção, confira a configuração no log, o retângulo de destino do blit e uma captura de scanout. Neste painel, o retângulo esperado é 1024×576 a partir de (0,96).

Patch e captura de referência em `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/`.
