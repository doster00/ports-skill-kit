# dtr-loader with no sound: libunity's FMOD does not find slCreateEngine

**Symptom:** Unity APK (FMOD embedded in libunity) in the `dtr-loader` portgen: log `dlopen("libOpenSLES.so") -> handle N`,
`dlsym(slCreateEngine) -> NULL`, `FMOD failed to initialize the output device (19)`. The loader's AudioTrack bridge is never used.

**How the loader resolves it** (`my_dlsym`, disassembled 2026-12-15): handle of a known library (table of 14 names, includes
`libOpenSLES.so`) → `nx_find_mod(name)` + `nx_lookup_in`; if there is no module, bionic table, `sc_android_sym`, EGL, JNI, `nx_lookup`.
So loading a module **with that name** resolves it, without touching the loader binary.

**Recipe (Stranger Things 1984):** `<ports>/strangerthings1984/experiments/sles/` + `load_sles()` in `adapter-mid/dtr-adapter.c`.
1. pmunity's `opensles.c` (MIT, wild1walker; `graveyard-keeper/portmaster-unity/runtime/android`) + `glue.c` → glibc `libsles-sdl.so`.
   **Link against the port's `runtime/lib`** (embedded glibc 2.30) with `-nostdlib` and `compat.h` (no `__isoc23_strtol`);
   linking against WSL's glibc yields GLIBC_2.34/2.38 and does not load.
2. `stub.c` → `libOpenSLES.so` with only the symbols (`sl*` + `SL_IID_*`).
3. In the adapter: `dlopen(shim)`, `nx_load(stub, "libOpenSLES.so")`, `nx_relocate`, `override_symbol` of each name to the shim's `dlsym`
   (works for data too: `SL_IID_x` becomes the shim's variable).

**State (2026-12-15, RG43H):** the mechanism works: FMOD finds the shim and the error changes from 19 to 60. FMOD creates the engine and mix and gives up
before `CreateAudioPlayer`, without calling another OpenSL function. The cause is outside OpenSL and is still open (see Stranger Things' STATUS.md).
An empty `getProperty` has already been ruled out as the cause. The adapter answers 48000/256 anyway.
- For testing over SSH: launch through the port's `.sh`. If another dtr port is open, the `/tmp/ports-android-display-<uid>.lock` lock makes it exit with code 3 and no new log.
