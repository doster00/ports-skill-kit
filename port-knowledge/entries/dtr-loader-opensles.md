# dtr-loader sem som: FMOD do libunity não acha slCreateEngine

**Sintoma:** APK Unity (FMOD embutido no libunity) no portgen `dtr-loader`: log `dlopen("libOpenSLES.so") -> handle N`,
`dlsym(slCreateEngine) -> NULL`, `FMOD failed to initialize the output device (19)`. A ponte AudioTrack do loader nunca é usada.

**Como o loader resolve** (`my_dlsym`, desmontado em 15/12/2026): handle de biblioteca conhecida (tabela de 14 nomes, inclui
`libOpenSLES.so`) → `nx_find_mod(nome)` + `nx_lookup_in`; se não houver módulo, tabela bionic, `sc_android_sym`, EGL, JNI, `nx_lookup`.
Logo: carregar um módulo **com esse nome** resolve, sem mexer no binário do loader.

**Receita (Stranger Things 1984):** `<ports>/strangerthings1984/experiments/sles/` + `load_sles()` em `adapter-mid/dtr-adapter.c`.
1. `opensles.c` do pmunity (MIT, wild1walker; `graveyard-keeper/portmaster-unity/runtime/android`) + `glue.c` → `libsles-sdl.so` glibc.
   **Ligue contra a `runtime/lib` do port** (glibc 2.30 embarcada) com `-nostdlib` e `compat.h` (sem `__isoc23_strtol`);
   ligar contra a glibc do WSL gera GLIBC_2.34/2.38 e não carrega.
2. `stub.c` → `libOpenSLES.so` só com os símbolos (`sl*` + `SL_IID_*`).
3. No adaptador: `dlopen(shim)`, `nx_load(stub, "libOpenSLES.so")`, `nx_relocate`, `override_symbol` de cada nome para o `dlsym` do shim
   (vale para dados: `SL_IID_x` passa a ser a variável do shim).

**Estado (15/12/2026, RG43H):** o mecanismo funciona: o FMOD acha o shim e o erro muda de 19 para 60. O FMOD cria engine e mix e desiste
antes do `CreateAudioPlayer`, sem chamar outra função OpenSL. A causa está fora do OpenSL e ainda está aberta (ver STATUS.md do Stranger Things).
`getProperty` vazio já foi descartado como causa. O adaptador responde 48000/256 mesmo assim.
- Para teste por SSH: lance pelo `.sh` do port. Se outro port dtr estiver aberto, a trava `/tmp/ports-android-display-<uid>.lock` faz sair com código 3 sem log novo.
