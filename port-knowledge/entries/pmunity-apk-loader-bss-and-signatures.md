# pmunity apk route: SIGSEGV loading a plugin with `.bss` in its own LOAD, and Java calls with dotted class names

- Observed scope: RG43H Pro (RK3562), dArkOS rg43h 1.13 (glibc 2.41); pmunity wild1walker origin/main `2c02e5b1`
  (2026-12-01), `apk` route, `ua_host64`; DREDGE Android 1.5.18, Unity 2021.3.45f2 IL2CPP arm64. Dates: 2026-12-01 to 12-02.
- Policy: this entry covers loading an original, unmodified game. Signature, integrity and license checks are never faked
  or bypassed; if a game depends on them, the route stops (see [protection-and-licensing.md](protection-and-licensing.md)).
  Section 3 below concerns an optional platform-services stub (Play Games sign-in), not a license check.

## 1. SIGSEGV in `memset` inside `so_dlopen` (plugin with a `.bss`-only segment)

- How to recognize: right after IL2CPP's "Locale en-US", `SIGSEGV code 2 (SEGV_ACCERR)`; the stack symbolized with
  `ua_host.debug` (`runtime/host/out/arm64/`, the shipped `ua_host` is stripped) gives `memset` ← `so_dlopen`
  (`loader/so_loader.c`) ← `load_library` (`host/ua_host.c`) ← `System.load` (`jni/up_android.c`). `x2` = bytes to the end
  of the page; address = base + `p_vaddr` of the last LOAD.
- Cause: plugins linked by a newer lld (e.g. `libAdaptivePerformance*.so` from the Adaptive Performance package) have an RW PT_LOAD
  **for `.bss` only** (`filesz 0`, `memsz > 0`) on its own page. `map_segments` only maps `p_filesz > 0`; the zero-fill
  did `memset(file_end…)` on a page still PROT_NONE. The Android linker maps anonymous pages.
- Discriminating test: `readelf -lW lib.so`: a LOAD with `FileSiz 0x000000` and `MemSiz > 0`; the fault address matches
  `base + p_vaddr` of that segment.
- Fix (local, not upstream): with `filesz == 0` and a page not belonging to the previous segment, map anonymous
  from `PAGE_DOWN(seg)`; only do the `memset` when the page is already mapped. Patch:
  `<ports>/dredge/src/pmunity-dredge-fixes.patch` (`so_loader.c` part).
- Result: with the fix DREDGE got past library loading, did the learning pass (RSS ~465 MB) and drew the
  loading screen at 31 fps at 1024x768.

## 2. Java call "UNIMPLEMENTED" although pmunity has the answer (class name with dots)

- How to recognize: in `log.txt`, `UNKNOWN static method X.m(Lcom.unity3d.player.UnityPlayerActivity;)Ljava/lang/Object; (placeholder)`
  followed by `UNIMPLEMENTED call …` for a method that `runtime/jni/up_services.c` registers with official types
  (`Landroid/app/Activity;`). In DREDGE: `PlayGames.getGamesSignInClient` → C# waits for sign-in forever → **infinite loading**.
- Cause: Unity's `AndroidJNIHelper.GetSignature` names an `AndroidJavaObject` by `getClass().getName()` (with
  **dots**). `fj_method_compatible` already accepts compatible types (subclass, Object), but `type_is_sub` looked up the class
  with dots and did not find it. Real Java accepts it.
- Fix (local): normalize `.`→`/` in `type_is_sub` and compare `.`/`/` as equal in `type_fit` (`jni/fakejni.c`).
  Same patch as above. `ua_host64` binary with both fixes: sha256 `c3c1a1b2…3411053` (`<ports>/dredge/build/ua_host64-fix2`).
- Status: **confirmed on the RG43H** (2026-12-02): the log shows "Play Games: a sign-in client made…" and the C# receives the sign-in status.

## 3. Play Games sign-in with InternalError hangs games that treat the error as an exception

- How to recognize: `[…] Authenticate Status: InternalError` and nothing after; the loading screen keeps drawing
  (normal fps), `Loading.Preload` thread stopped. In DREDGE, `GoogleSignInStrategy.TrySignInAsync` does
  `throw new Exception("… Internal Error")` inside the async when the status is 1; the exception is swallowed and the
  completion callback never runs. Only `Canceled` (2) proceeds.
- Cause: `up_services.c` returned a **failed** Task for `GamesSignInClient.isAuthenticated/signIn` (= device without Play Games);
  the GPGS plugin maps failure → InternalError, success with `isAuthenticated()==false` → Canceled.
- Fix (local): fakejni Tasks with `res` and no `ex` are successful (`isSuccessful`, `getResult`,
  `addOnSuccessListener` → `onSuccess(res)`, `addOnFailureListener` does not call); `isAuthenticated`/`signIn` return a successful
  Task with `AuthenticationResult.isAuthenticated()=false` (= Play Games present, no account). Same patch as above.
  The `runtime/jni/test/test_unityplayer.c` test ("Play Games v2" block) still expects the failure: update it before submitting.
- How to find the case in another game: Il2CppDumper (`DOTNET_ROLL_FORWARD=Major` on new .NET) + disassemble the login async's
  `MoveNext` (llvm-objdump in WSL; `bl` names from `script.json`).
- Result: DREDGE reached the main menu (`ua_host64` sha256 `f551cdf5…`).

## Limits
- Both are general runtime bugs, not game-specific: they apply to any Unity APK on the `apk` route with plugins of this layout or
  `AndroidJavaClass` calls passing objects. Check whether upstream already fixed them before reapplying the patch.
- Rebuilding the runtime under QEMU takes ~12–15 min (only `jni` + `host`); `ua_host.debug` is the file to symbolize with.

## Source
`<ports>/dredge/STATUS.md`; logs `/tmp/dredge-m1`, `/tmp/dredge-m2` on the RG43H (volatile); capture `captures/now1.png`.
