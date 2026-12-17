# Wine on dArkOS (armhf and box86)

- Scope: dArkOS (Debian 13, glibc 2.41) on the RG52, Nov 2026. Diablo II RUS (Wine 4 armhf + ARM-recompiled game) runs;
  Lone Fungus (Clickteam x86, box86 0.3.9 + Wine 9 x86 Kron4ek) opens and draws at 1280x720.
- Required fixes:
  1. `GLIBC_TUNABLES=glibc.rtld.execstack=2`: without it glibc 2.41 refuses the .so ("cannot enable executable stack") and Wine says "Bad EXE format".
  2. Ports made for KNULLI/muOS reject the firmware: force the platform (`D2_PLATFORM=muos`).
  3. Launchers that `mount` need root on dArkOS (ports run as `ark`): re-exec with `sudo -E`.
  4. Wine needs links/permissions: prefix and runtime on ext4 (rootfs or loop image), never on exFAT.
  5. Video: headless Westonpack (PortMaster's `weston_pkg_0.2`) + Xwayland + SDL2 presenter (Diablo II's `display.py`).
     Xwayland asked for "Authorization required": allow `localuser:ark` (`xallow.py`). Capture: the largest visible window (the root gives BadMatch).
  6. wineserver called by an intermediary at `/home/ark/lf/bin/wineserver` (Lone Fungus).
- **x86-64 Wine under box64 on the RG43H (2026-11-30, Animal Well):** box64 v0.4.4 cross-compiled (trixie sysroot) runs;
  it needs box64's own x86-64 libs (`x64lib/`: libgcc_s, libstdc++) in `BOX64_LD_LIBRARY_PATH` if there is no
  `make install`. The dArkOS RG43H kernel has **39-bit VA**: Wine 11.x aborts (`virtual.c set_mem_area_state`
  assert); **Wine 9.0 (Kron4ek amd64) works** (prefix in 54 s). The `null` graphics driver does not serve D3D: DXGI wants
  GL or Wine's Vulkan, and both require winex11/winewayland. Details: `<ports>/animal-well/STATUS.md`.
- **X server without installing anything (2026-12-01):** Xvfb + xkbcomp + libXfont2/libfontenc/libGL* from Debian trixie extracted
  into a folder. Xvfb looks for xkbcomp at the fixed path `/usr/bin`: swap the string "/usr/bin" (one occurrence) for
  "/tmp/xkb" in the binary and copy xkbcomp there. The keyboard data (`/usr/share/X11/xkb`) already exists on dArkOS.
- **A DLL that rewrites already-executed code** (e.g. a self-modifying `steam_api64.dll`) falls under box64 0.4.4's dynarec;
  with `BOX64_DYNAREC=0` it passes (slow). See `vulkan-display-single-instance.md` for presentation through `VK_KHR_display`.
- Limits: x86-64 D3D11/12 is not realistic on the Mali (see `vulkan-descriptor-indexing.md`); box86 performance on the A53 not measured.
- Source: `<ports>/diablo2-rus-darkos`, memory `lone-fungus` (scripts in the session scratchpad, not durable).
