# Wine no dArkOS (armhf e box86)

- Escopo: dArkOS (Debian 13, glibc 2.41) no RG52, nov/2026. Diablo II RUS (Wine 4 armhf + jogo recompilado ARM) roda;
  Lone Fungus (Clickteam x86, box86 0.3.9 + Wine 9 x86 Kron4ek) abre e desenha em 1280x720.
- Correções necessárias:
  1. `GLIBC_TUNABLES=glibc.rtld.execstack=2` — sem isso a glibc 2.41 recusa o .so ("cannot enable executable stack") e o Wine diz "Bad EXE format".
  2. Ports feitos para KNULLI/muOS recusam o firmware: forçar a plataforma (`D2_PLATFORM=muos`).
  3. Launchers que fazem `mount` precisam de root no dArkOS (ports rodam como `ark`): re-exec com `sudo -E`.
  4. Wine precisa de links/permissões: prefixo e runtime em ext4 (rootfs ou imagem em loop), nunca no exFAT.
  5. Vídeo: Westonpack headless (`weston_pkg_0.2` do PortMaster) + Xwayland + apresentador SDL2 (`display.py` do Diablo II).
     Xwayland pedia "Authorization required": liberar `localuser:ark` (`xallow.py`). Captura: maior janela visível (a raiz dá BadMatch).
  6. wineserver chamado por um intermediário em `/home/ark/lf/bin/wineserver` (Lone Fungus).
- **Wine x86-64 sob box64 no RG43H (30/11/2026, Animal Well):** box64 v0.4.4 compilado cruzado (sysroot trixie) roda;
  precisa das libs x86-64 do próprio box64 (`x64lib/`: libgcc_s, libstdc++) em `BOX64_LD_LIBRARY_PATH` se não houver
  `make install`. O kernel do dArkOS RG43H tem **39 bits de VA**: Wine 11.x aborta (`virtual.c set_mem_area_state`
  assert); **Wine 9.0 (Kron4ek amd64) funciona** (prefixo em 54 s). Driver gráfico `null` não serve para D3D: DXGI quer
  GL ou o Vulkan do Wine, e os dois exigem winex11/winewayland. Detalhes: `<ports>/animal-well/STATUS.md`.
- **Servidor X sem instalar nada (01/12/2026):** Xvfb + xkbcomp + libXfont2/libfontenc/libGL* do Debian trixie extraídos
  numa pasta. O Xvfb procura o xkbcomp no caminho fixo `/usr/bin`: trocar a string "/usr/bin" (uma ocorrência) por
  "/tmp/xkb" no binário e copiar o xkbcomp para lá. Os dados de teclado (`/usr/share/X11/xkb`) já existem no dArkOS.
- **DLL que reescreve código já executado** (steam_api64 de repack do Animal Well) cai sob o dynarec do box64 0.4.4;
  com `BOX64_DYNAREC=0` passa (lento). Ver `vulkan-display-uma-instancia.md` para a apresentação por `VK_KHR_display`.
- Limites: x86-64 D3D11/12 não é realista no Mali (ver `vulkan-descriptor-indexing.md`); desempenho de box86 no A53 não medido.
- Fonte: `<ports>/diablo2-rus-darkos`, memória `lone-fungus` (scripts no scratchpad da sessão, não duráveis).
