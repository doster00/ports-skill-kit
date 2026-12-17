# Unity 2021.3 IL2CPP on the `unity6-gles3` loader (DREDGE, 2026-12-03)

## Endless loading on New Game / controller ignored: Firebase Analytics
- DREDGE, RG43H, 2026-12-03. Without `libFirebaseCppApp` loaded, the 1st analytics call throws
  `EntryPointNotFoundException SWIGRegisterExceptionCallbacks_*`; thrown inside a game event, it cuts the rest
  of the chain (save written, scene never loads). Fix: `DTR_NOOP=AnalyticsManager::OnXxx:n,...` (void methods of the
  game, its own class). After that the d-pad started navigating the menu (probable cause: `OnInputChanged`; not isolated).
- Finding the exception without a log: gdb with a breakpoint on the function called by `il2cpp_raise_exception` (x0 = exception; klass at +0,
  name at klass+0x10, `System.String` message at +0x18). Uprobes do not work: this loader maps the `.so` as rwx.
  Script: `<ports>/dredge/scripts/gdb-il2cpp-exc.py`.

- `unity6-gles3` runs Unity 2021.3 (GLES3, RG43H); it is not only 2022+. Swap the package with `licenses/patch-package.py`.
- `dtr-loader` has a single reference to the fixed package (it can be swapped: `ports/dredge/scripts/patch-package-dtr.py`),
  but it does not handle Play Games and crashed with a null pointer.
- Endless loading screen after `TrySignInAsync Have an instance`: Unity 2021's AndroidJavaProxy reads
  `UnityPlayerActivity.mUnityPlayer`; the loader returns null and the exception disappears in the async. The adapter returns the Activity
  (`ports/dredge/src/dtr-adapter-munityplayer.patch`).
- `BillingClient.newBuilder -> 0` hangs the loading. The game's store/billing and entitlement checks are not to be faked: if the
  game needs them to run, stop and report it. Never force a purchase or entitlement.
- The loader normalizes JNI signatures with dots: do not "fix" its table.

## P/Invoke into a game's own lib that uses JNI (Battle Chasers, 2026-12-06)
- Symptom: black screen at 30 fps, `EntryPointNotFoundException ... 'Platform_initFramework' in 'CoreFrameworkNative'`.
- `DTR_LOAD_LIBS=libX.so` makes the lib a loader module; if it stores the JavaVM in `JNI_OnLoad` (SIGSEGV in
  `jniGetEnv`/`_JavaVM::GetEnv` with x0=0), `DTR_JNI_ONLOAD=libX.so` is needed too. With both, the HandyGames framework started.

## Unity 2022.3 notes (2026-12-16)
- FMOD in a 2022.3 APK loads by itself through the adapter (`nx_load(libfmod.so)`, `FMOD AudioDevice -> SDL`): it does **not** need preload.
- `DTR_LOAD_LIBS` and `DTR_JNI_ONLOAD` separate with a **comma** (`a.so,b.so`); with a space it becomes a single name ("missing").
- `DTR_NOOP` without a namespace does not find a class that has a namespace and does not warn: use `Ns.Class::Method:n`.
  It is applied at frame change; it serves for the `Awake` of a scene loaded after the first frames. Never use it on code that decides license, account, subscription or purchase.
- An exception in `Awake` cuts the rest of `Awake` and the game stays stuck on the splash with no visible error.
- `/proc/self/maps` with this loader: before each `.so`'s loaded image there is an `r--p 00000000` view of the whole file;
  code that takes the 1st line as the base hooks the wrong copy.
- Il2CppDumper 6.7.46 (net7) runs with .NET 11 using `DOTNET_ROLL_FORWARD=Major`; it accepts metadata v31 (2022.3).
- The game process is `ld-linux-aarch64.so.1 ... unity6-gles3`, not `dtr-loader`: killing by the wrong name leaves the game alive and ES comes up black (pageflip -16).
