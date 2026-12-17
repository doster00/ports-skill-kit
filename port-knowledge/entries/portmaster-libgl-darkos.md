# Port PortMaster com gl4es não abre no nosso dArkOS (libgl_dArkOS.txt incompleto)

**Sintomas:** "Could not open window", `EGL_BAD_DISPLAY`, ou no MonoGame/FNA
`MonoGame requires either ARB_framebuffer_object or EXT_framebuffer_object` (Stardew Valley, 08/12/2026).

**Causa:** o `portmaster-e2big.sh` da nossa imagem cria `/opt/system/Tools/PortMaster/libgl_dArkOS.txt` sem
`LIBGL_ES/LIBGL_GL/LIBGL_FB`. O launcher usa esse arquivo no lugar do `libgl_default.txt`, `LIBGL_ES` fica vazio,
o bloco `SDL_VIDEO_GL_DRIVER=.../gl4es` não roda e o SDL pega o GL do sistema (sem FBO de desktop).
Em port armhf, o mesmo script ainda injeta `LIBGL_GLES` de 64 bits (Iconoclasts).

**Correção no launcher** (antes do `if [[ "$LIBGL_ES" != "" ]]`):

```bash
[ -z "$LIBGL_ES" ] && export LIBGL_ES=2
[ -z "$LIBGL_GL" ] && export LIBGL_GL=21
[ -z "$LIBGL_FB" ] && export LIBGL_FB=4
```

**Correção no sistema (não feita, falta autorização):** `libgl_dArkOS.txt` começar com `source libgl_default.txt`;
pular `LIBGL_GLES` quando `PORT_32BIT=Y`.
