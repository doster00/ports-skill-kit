# Unity 6 (APK) aborts with "Overflow in memory allocator" right after reading a null String field from the fake JNI

**Symptom:** `E/Unity: Overflow in memory allocator.` → SIGTRAP (or SIGSEGV in libc memcpy) before the 1st frame,
right after `[fj] read of unknown field android/os/Build.SOC_MODEL` (or another `Ljava/lang/String;` "value 0/null").

**Cause (Apple Knight 2, Unity 6000.5.4f1 armv7, 2026-12-08):** libunity converts the Java String to UTF-16 and allocates
`len*2`; with a null object the size becomes ≈0xFFFFFFFF and `MemoryManager::Allocate` falls into `WarnAdditionOverflow`
(MemoryManager.cpp). Symbolization: the string "Overflow in memory allocator." + "WarnAdditionOverflow" referenced by the
function of the trace's frame (capstone over the APK's libunity; libunity has no symbols).

**Fix:** give values to the new static fields of `android/os/Build` (API 31+) in pmunity's `runtime/jni/up_android.c`:
```c
fj_static_string(B, "SOC_MODEL", "RK3326");
fj_static_string(B, "SOC_MANUFACTURER", "Rockchip");
```
Null `Configuration.*Dp` fields and `getMaximumWindowMetrics` did **not** prevent the frame in this game.
General rule: with an abort right after "read of unknown field ... String", fill in that field before suspecting anything else.
Scripts: `<ports>/appleknight2/scripts/{fj-patch-soc.sh,fj-build.sh,r36s-cycle.sh}`.


## Integer.parseInt returns 0 (Stranger Things 1984, 2026-12-16)
dtr-loader's fake JNI does not handle `java/lang/Integer.parseInt(String)` and returns 0. Unity's FMOD reads
`AudioManager.getProperty(OUTPUT_SAMPLE_RATE/FRAMES_PER_BUFFER)` and passes it through parseInt: with 0 it creates the OpenSL engine+mix and
gives up with error 60 (FMOD_ERR_OUTPUT_INIT) without calling CreateAudioPlayer. Symptom in the verbose log: `jni: unhandled ... parseInt -> 0`.
Fix: hook CallStaticIntMethod/V/A (indices 129–131) in the adapter —
`<ports>/strangerthings1984/experiments/adapter-mid/dtr-adapter.c` (`parse_int`, `my_scall_int*`). Applies to
any dtr/fakejni port that reads a number from a Java string (look for `unhandled` with `parseInt`/`valueOf` in the log).
