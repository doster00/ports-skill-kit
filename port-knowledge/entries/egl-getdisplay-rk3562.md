# EGL init failed (0x3000) em RK3562 com port feito para R36S

- Escopo: libmali g52-g29p1 (RK3562: RG43H/V, RG52), ports XBE recomp do R36S: Red Dead Revolver (nov/2026) e
  NFS Carbon (`nfsc-carbon`, 01/12/2026: mesma lib, mesmo bloco no launcher, 30 fps no RG43H).
- Reconhecer: `EGL init failed (0x3000)` ou EGL_NO_DISPLAY sem erro; o jogo faz DRM/GBM próprio e chama `eglGetDisplay(gbm_device)`.
- Causa: a libmali do R36S só tem GBM; a do RK3562 tem X11+Wayland+GBM e, sem `DEFAULT_DISPLAY` na config dela,
  cai no winsys "linux". A variável de ambiente `DEFAULT_DISPLAY=gbm` **não** funciona.
- Correção: `libEGL.so.1` própria (NEEDED libMali.so) que troca `eglGetDisplay` por `eglGetPlatformDisplay(EGL_PLATFORM_GBM_KHR)`;
  o launcher põe a pasta no `LD_LIBRARY_PATH` só quando `gpuinfo` diz G52. Confirmado no RG43H pelo usuário.
- Relacionado: port de terceiros com `libMali.so` embutido que cai em EGL → usar a libmali do firmware (`display.mali = firmware` no apkport).
- Fonte: memória `rdr-revolver-rk3562`; fonte do shim no WSL `~/rdrfix/eglfix.c`.
