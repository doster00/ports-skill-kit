# Android arm64 .so (NativeActivity) loader on glibc: ABI pitfalls

- Scope: an Android arm64 `.so` with `android_native_app_glue` embedded, loaded by hand into a glibc process (dArkOS
  Debian 13, glibc 2.41, RK3562). Seen in Rush Rally Origins (Nov 2026). Code: `<ports>/rush-rally-origins/src`
  (`elf_loader.c`, `bionic.c`, `ndk.c`, `jni.c`), reusable for another native APK.
- This applies to original, unmodified games only. Signature, integrity and license checks are never faked or bypassed;
  if a game depends on them, the route stops (see [protection-and-licensing.md](protection-and-licensing.md)).
- The `nextos_ports_android` skeleton (new-port.sh) **is not usable without review**: only 2 PT_LOAD, no external ABS64,
  no `pthread_*_fake`, `android_app` without `contentRect`, JNI table with wrong indices, no AAssetManager.

## Confirmed pitfalls
1. **SIGBUS in mutexes**: bionic `pthread_mutex_t`/`cond`/`rwlock`/`sem_t` are `int32[]` (alignment 4). Storing an 8-byte
   pointer with an atomic, or using the glibc object in place, breaks. Fix: 1st int32 = 0x10000 + index into a table of
   glibc objects; values < 0x10000 are static initializers (mutex: 0, RECURSIVE 0x4000, ERRORCHECK 0x8000).
2. Different sizes: mutex 40 vs 48, attr 56 vs 64, sem 16 vs 32 → wrappers; bionic LP64 `sigaction` has `sa_flags` first;
   `sysconf` uses other constants (`_SC_PAGESIZE` 0x27, `_SC_NPROCESSORS_ONLN` 0x61); `strerror_r` is XSI
   (`__xpg_strerror_r`); `__sF`/`stdin`/`stdout`/`stderr` need translation; `getaddrinfo` returns bionic codes.
3. `dl_iterate_phdr` must include the hand-loaded `.so`, otherwise its C++ exceptions cannot find `.eh_frame`.
4. A symbol **defined** in the `.so` must never be replaced by `dlsym` (its libc++ is not the system libstdc++).
5. Link with `-Wl,--no-as-needed -lGLESv2 -lz`, because GL symbols are resolved at relocation time, before SDL comes up.
6. Fortify: `realpath` requires a `PATH_MAX` buffer (otherwise "buffer overflow detected" before anything else).
7. EGL: the game may test `EGL_RENDERABLE_TYPE & EGL_OPENGL_ES2_BIT` in `eglGetConfigAttrib` and **not create a context**
   if it gets 0 → black screen with `SwapBuffers` "without GL". Return 4.
8. Lifecycle: call the `.so`'s own `ANativeActivity_onCreate`, then onStart/onResume/onNativeWindowCreated/
   onInputQueueCreated/onWindowFocusChanged; this requires a real ALooper (`addFd` + `pollOnce` with poll on fds).
9. Input may depend on the Java side (e.g. `RuInputGamepad.AssignUnusedDevice/GetDeviceExists`): without it the game
   ignores keys (`handled=0`). Logging every unknown JNI call shows what is missing.
10. **`EGL_MIN/MAX_SWAP_INTERVAL` = 0 hangs the game** (2026-12-01, R36S): the engine builds its fps list as
    `rate/interval` for each interval between MIN and MAX; with 0 and 0 the list becomes `{0}`, `1/0 = inf` goes to the frame
    limiter and the main thread spins forever (state R, `sched_yield`/`clock_gettime`, render stopped, black screen
    "when entering the race"). Answer MIN=1, MAX=2 (or whatever Android would report) in `eglGetConfigAttrib`.
11. **Virtual keyboard** (`OpenUpSimpleTextInput` and similar): the game goes modal waiting for Java. Answer later, on the
    looper thread, by calling the `Java_..._onTextInputCancelled/Recieved` exported by the `.so` itself.
12. **Relative path**: the game may write saves to the current directory, ignoring `internalDataPath` → `chdir(savedir)`.
13. **OpenSL ES pumped on the looper chops the audio**: if queue callbacks only run in `ALooper_pollOnce`, the interval becomes
    the frame time (200–1000 ms under load) and the buffer drains. Do it as Android does: a dedicated thread calling the callbacks
    every ~5 ms, short lock only around the structures (never held during game code), Destroy waits for a running callback.
    Rush Rally: underruns 10–16 per 5 s → 0. Also check the inherited mixer gain (the NextOS shim attenuated ~24 dB).
14. **Slow startup from shaders**: Android gives the driver a blob cache; without it everything is recompiled. See
    [mali-shader-cache-blob.md](mali-shader-cache-blob.md).
15. **False `__stack_chk_fail` in arm64 .so** (2026-12-03, Wonder Boy): arm64 Bionic reads the canary from `tpidr_el0+40`
    (TLS slot 5), not from `__stack_chk_guard`. On glibc, tp+16 onwards is static TLS, and a lib (Mali/SDL) may write to tp+40
    in the middle of the function (e.g. `SDL_GL_CreateContext`). Fix: in the loader executable, `__thread uintptr_t r[8] __attribute__((aligned(16)))`
    as the first object, and check with `readelf -sW` that it sits at offset 0 of PT_TLS (covers tp+16..80). Diagnosis: the disassembly shows `mrs xN, tpidr_el0; ldr x8,[xN,#40]`.
    The Rush Rally loader did not have this fix (applied on 2026-12-08 together with items 16 and 18, RR unchanged on the R36S) and broke on RG2 (the `egl_shim` `last_context` landed on tp+40, written in
    `MakeCurrent` → "stack smashing detected"). Prefer an **initialized** block (`.tdata` comes before `.tbss`, so it sits at
    offset 0 regardless of link order): `main.c` in `<ports>/recklessgetaway2/src`.
16. **More than one executable PT_LOAD** (RG2, 2026-12-08): the RR loader only protected the last PF_X as R+X; the rest of the code
    stayed RW → SIGSEGV with address = pc in the first function called. Protect every PF_X (`elf_loader.c` in RG2).
    A small extra PF_X with `DT_INIT` is a sign of native PairIP, which stops the route: see [protection-and-licensing.md](protection-and-licensing.md).
17. **NDK `libc++_shared.so`** (DT_NEEDED): load it as the 2nd module before the game and resolve its C++ imports
    (`std::__ndk1`, `__cxa_*`, `__gxx_personality_v0`, `__emutls_get_address`) against it, except `__cxa_atexit`/`__cxa_finalize`
    (libc). `dl_iterate_phdr` must list both modules (the unwinder finds `.eh_frame` through it).
18. **SDL replaces the SIGSEGV handler**: after `SDL_Init`/window creation, the faulting pc disappears (libc `raise` shows up). Reinstall the
    loader's handler right after creating the window; use `dladdr` to name frames outside the loaded `.so` files.
19. **Analytics-only third-party libs** (Miniclip `libmc*`): stubs with the mangled name via `__asm__("_ZN2mc…")` + `-rdynamic`;
    an NDK `std::string` returned by value = 24-byte struct (sret in x8); short string: byte0 = size<<1. `mcstub.c` in RG2.

## Diagnosing a hang without a crash
`/proc/<pid>/task/*/{comm,stat,wchan}` + `gdb -p <pid> -batch -ex 'thread apply all bt'`: a thread in **R** inside the `.so`
= active loop (not a deadlock); convert PC−base to a symbol with `nm -D` (the `.so` exports almost everything) and read the fields with
`x/8fw $x19+N`. In Rush Rally: `scripts/addr2sym.py`, `scripts/disfunc.sh`.

## Discriminating test
**Pink replacement texture or black stage with the OBB available (Wonder Boy, RG43H):** compare the extracted tree with the OBB mounted read-only. The presence of `shaders/` does not prove the extraction contains the atlases and other resources. If the original OBB is available and the engine accepts its tree directly, prefer mounting it and validate on the stage that failed. Evidence in `<ports>/wonderboy/experiments/2026-12-03-video-obb.md`.

Per-phase log (`[loader]` unresolved imports, constructors, onCreate, traced EGL, `key N -> handled=X`) + kmsgrab
(RK3562) or own capture via `glReadPixels` in `eglSwapBuffers` on request (R36S, where kmsgrab does not work).
- **Old FMOD Ex (4.44) in an ARMv7 guest on an AArch64 kernel refuses with `FMOD_ERR_NEEDSHARDWARE`** before opening audio: it looks for `vfp`/`neon`
  in `/proc/cpuinfo`, and the AArch64 kernel writes `fp`/`asimd`. NextOS fix in Titan Souls: when the guest reads `/proc/cpuinfo`, append
  `vfp vfpv3 vfpv3d16 neon` only when `fp`/`asimd` exist (per-game rule, not global). Source: github.com/NextOs-Ports/titansouls-nextos (GPL-3.0,
  port adapter; the framework is not published), README of 2026-12-01. Another lesson from there: Mali-400/450 (Utgard) runs fragment in FP16, so a coordinate
  on a 1024 px atlas can round to the neighboring tile (1 px grid).
