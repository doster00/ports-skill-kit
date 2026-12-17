# dtr-loader: extra native game lib (Wwise etc.) with OpenSL ES and AAssetManager

**Symptom:** a lib loaded by `DTR_LOAD_LIBS` (e.g. `libAkSoundEngine.so`) is left with N unresolved relocations and gets SIGSEGV at
address 0 on the first native call (Wwise: `AkInitializer.Awake` right after "Setting Plugin DLL path to: NULL").

**Cause:** dtr-loader provides neither `libOpenSLES` nor `AAsset*` (libandroid). Imports bound through DT_NEEDED are resolved at
relocation: they must exist as a loader module **before** the lib's `nx_relocate`.

**Fix (Death's Door, 2026-12-16):** in the adapter's `load_extra`, before the `DTR_LOAD_LIBS` block:
- `load_sles()` — stub module `libOpenSLES.so` + glibc OpenSL→SDL2 shim (pmunity, MIT, wild1walker). Source: `<ports>/strangerthings1984/experiments/sles/`.
- `load_aasset()` — stub module `libandroid.so` with the 8 `AAsset*` + functions in the adapter that open `<folder>/assets/<name>`.
  Source: `<ports>/deathsdoor/experiments/adapter/` (`dtr-adapter.c`, `aasset/stub.c`).
- Common technique: `nx_load(stub, "<name>.so")` + `nx_relocate` + `override_symbol` by name.
- List the lib's imports with pyelftools (`SHN_UNDEF`) to see which are missing.

**Static constructors (2026-12-16, solved):** `nx_load` + `nx_relocate` do NOT run the lib's `INIT_ARRAY`. The loader exports
`void nx_run_init(void *mod)` (idempotent); call it after `nx_relocate` (in the adapter: `DTR_NO_RUN_INIT=1` turns it off).
Without it, globals with constructors stay zeroed. In Wwise, `CAkBankList::m_BankListLock` (CAkLock, which asks for a RECURSIVE mutex)
became a NORMAL mutex lazily created by the loader's `slot()`, and the bank thread deadlocked on itself right after
"Sound engine initialized" (`gdb`: futex owner = its own LWP, `kind`=512 → normal type).
- Deadlock diagnosis with gdb python: `<ports>/deathsdoor/scripts/dd-hang.sh` + `dd-hang.gdb` (chain by x29,
  mutex words with owner/kind) + `dd-got.gdb` (where each import's GOT entry points).

# dtr-loader: emulated EGL only advertises ES2 → Unity creates a GLES2 device

**Symptom:** a Unity (2021) game runs, frames advance, but the screen stays BLACK. Log: `Desired shader compiler platform 5 is not
available in shader blob` (5 = GLES20) and `Invalid pass number (1) for Graphics.Blit` every frame; GL_VERSION says ES 3.2.

**Cause:** on dtr-loader's SDL path, `eglGetConfigAttrib(EGL_RENDERABLE_TYPE)` returns 4 (ES2_BIT only) and
`eglQueryContext(EGL_CONTEXT_CLIENT_VERSION)` returns 2. The real Mali context is ES 3.2, but Unity trusts EGL and picks
GLES2; a game exported with GLES3 only is left with no shaders (error fallback).

**Fix (Death's Door):** `egl_es3()` in the adapter swaps the two constants in memory (`0x2315c`: `mov w1,#4`→`#0x44`;
`0x23860`: `mov w1,#2`→`#3`) only if the bytes match (dtr-loader sha256 `ca09a645…`); `DTR_NO_EGL_ES3=1` turns it off.
Source: `<ports>/deathsdoor/experiments/adapter/dtr-adapter.c`. Loader base = `&nx_load - 0x34968` in this build.
Result: title screen via kmsgrab on the RG43H. Applies to any dtr-loader Unity with "platform 5" in the log.

## Wwise with no sound on dtr-loader: dlopen("libaaudio.so") "succeeds" (Death's Door, 2026-12-16)
Symptom: Wwise initializes, but logs `Hardware audio subsystem stopped responding. Silent mode is enabled.` and no OpenSL call reaches the shim.
Cause: the loader answers `dlopen(libaaudio.so) -> global scope`; Wwise (2019.2+) picks AAudio and `dlsym(AAudio_createStreamBuilder)` returns NULL.
Fix: stub module `libaaudio.so` + `override_symbol` with AAudio→SDL2 (`ports/deathsdoor/experiments/adapter/dtr-adapter.c`, `load_aaudio`;
stub in `experiments/adapter/aaudio/`). Also works for Unity 6000.5 (FMOD via AAudio). See it with `DTR_VERBOSE=1`: `dlopen(libaaudio.so)`.
