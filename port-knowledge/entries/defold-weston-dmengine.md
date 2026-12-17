# Defold game from Android running on the Linux dmengine

- Scope: Level Devil 1.5.0, Defold 1.13.1 Linux ARM64 (unstripped debug build), RG52, dArkOS 1.8, Nov 2026.
- Route: `game.arcd/.arci/.dmanifest/.projectc` data from the APK + the official `dmengine` of the same version; the APK's Java/pairip code is not used.
- Video: `wp_weston` from the `weston_pkg_0.2` runtime with `-B drm --renderer=gl`; the engine runs as a Wayland client. **Do not use westonwrap/crusty
  on the RG52: `libcrusty` segfaults.** Use the runtime's `lib_aarch64/extra_wayland` (the system `libwayland-egl` does not export `wl_egl_window_*`).
  Portrait panel: `transform=rotate-270`. Weston zeroes the brightness: save and restore it.
- Missing native extensions: `ldext.so` (LD_PRELOAD) finds `dm_luaL_openlibs` in the .symtab and runs a `prelude.lua` with stubs.
- Input: dmengine reads `/dev/input` directly; deny `/dev/input/*` (`LDEXT_NOJOY=1`) and use only gptokeyb.
- `harbourmaster runtime_check` failed (KeyError 'runtime'): runtime copied by hand into `PortMaster/libs`.
- Source: `<ports>/level devil/` (`release/`, `src/ldext.c`, `src/arc.py` reads the arci v6 format).
