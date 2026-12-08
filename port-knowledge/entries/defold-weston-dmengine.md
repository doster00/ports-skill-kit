# Jogo Defold de Android rodando no dmengine Linux

- Escopo: Level Devil 1.5.0, Defold 1.13.1 Linux ARM64 (build debug não stripado), RG52, dArkOS 1.8, nov/2026.
- Rota: dados `game.arcd/.arci/.dmanifest/.projectc` do APK + `dmengine` oficial da mesma versão; código Java/pairip do APK não é usado.
- Vídeo: `wp_weston` da runtime `weston_pkg_0.2` com `-B drm --renderer=gl`; motor como cliente Wayland. **Não use westonwrap/crusty
  no RG52: `libcrusty` dá segfault.** Use `lib_aarch64/extra_wayland` da runtime (a `libwayland-egl` do sistema não exporta `wl_egl_window_*`).
  Painel em pé: `transform=rotate-270`. O Weston zera o brilho: guarde e reponha.
- Extensões nativas ausentes: `ldext.so` (LD_PRELOAD) acha `dm_luaL_openlibs` na .symtab e roda um `prelude.lua` com stubs.
- Controle: o dmengine lê `/dev/input` direto; negar `/dev/input/*` (`LDEXT_NOJOY=1`) e usar só gptokeyb.
- `harbourmaster runtime_check` falhou (KeyError 'runtime'): runtime copiada à mão para `PortMaster/libs`.
- Fonte: `<ports>/level devil/` (`release/`, `src/ldext.c`, `src/arc.py` lê o formato arci v6).
