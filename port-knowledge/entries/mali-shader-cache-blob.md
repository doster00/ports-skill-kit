# Slow startup from shader compilation: EGL blob cache in libmali

- Scope: Android GLES game loaded by its own loader (without the Android EGL) on Linux libmali. Seen in Rush Rally
  Origins, R36S (Mali-G31, `libmali-bifrost-g31-rxp0-gbm.so`, dArkOS Debian 13), 2026-12-01.
- Symptom: ~60 s startup at 5–9 fps on **every** run; `top -H` shows the render thread at 100% CPU and `gdb`
  puts it inside `libGLESv2` (shader compiler). The game's own shader cache is empty or nonexistent.
- Cause: on Android the system registers a blob cache with the driver (`EGL_ANDROID_blob_cache`) and compiled shaders
  persist between runs. Many games depend on it (in Rush Rally the program cache of the Android build is `ret`).
  Outside Android nobody registers one, so the driver recompiles everything every time.
- Fix: register get/set writing to disk, right after creating the first context (current, so the display exists):
  1. `eglGetProcAddress("eglSetBlobCacheFuncsANDROID")`; if it returns NULL (the case with the R36S g31 libmali),
  2. `dlsym(libEGL, "egl_register_gles_blob_cache_callbacks")`, same signature `(EGLDisplay, set, get)`; it stores the
     callbacks in the display (+456/+464) and forwards them to GLES. It refuses a second registration.
  Callbacks in Android format: `void set(const void*key, long ks, const void*val, long vs)`,
  `long get(const void*key, long ks, void*val, long vs)` (returns the size; copies only if it fits).
- Measured result: 1st run writes 747 blobs (12 MB); 2nd reads 1632 and the title is reached in ~35 s instead of ~70 s, correct image.
- Code: `<ports>/rush-rally-origins/src/shadercache.c` (one file per blob, name = FNV-64 of the key, key
  checked on read, written via tmp+rename; `RR_SHADERCACHE=0` turns it off).
- Not confirmed: other libmali builds (RK3562 g29p1/G52). Check the symbol with `nm -D` before assuming.
