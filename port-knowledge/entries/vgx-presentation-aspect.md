# Game aspect ratio and presentation in VGX

In NSMBW on the RG43H, `SCGetAspectRatio=1` and `aspect=16:9` indicated that the game received the widescreen mode. The final blit in `runtime/src/hle/gx_vgx/nsmbw_vgx.cpp` still filled the panel's 1024×768. VGX's implementation of `AuroraSetViewportPolicy` was empty.

To validate an aspect-ratio change, check the configuration in the log, the blit's destination rectangle and a scanout capture. On this panel, the expected rectangle is 1024×576 starting at (0,96).

Patch and reference capture in `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/`.
