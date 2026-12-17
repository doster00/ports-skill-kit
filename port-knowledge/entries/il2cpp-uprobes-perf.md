# IL2CPP with no log: find where the game stops with `perf probe` (uprobes) and the dump

- Observed scope: RG43H Pro, dArkOS rg43h 1.13 (`perf` and `gdb` installed), pmunity `apk` route, DREDGE (Unity 2021.3
  IL2CPP arm64), 2026-12-02. Applies to any IL2CPP game loaded from a file (`libil2cpp.so` mapped from the card).

## When to use
A release build logs nothing (`Debug.Log` removed) and the game sits in a stalled state (endless loading,
unresponsive menu) but keeps drawing. Sampling `perf record` does not show who is **waiting** (no CPU).

## How
1. Dump: Il2CppDumper (`DOTNET_ROLL_FORWARD=Major dotnet Il2CppDumper.dll libil2cpp.so global-metadata.dat out`).
   Stored copy: `tools/recomp/il2cppdumper/` (v6.7.46, net7; run with `< /dev/null`, otherwise it hangs on "Press any key").
   **Does not read metadata v39 (Unity 6000.3)**: "not a supported version[39]" (Minishoot, 2026-12-09). Without a dumper, class/method
   names still come out of the `global-metadata.dat` strings (regex in Python).
   `script.json` → RVA → name map (`ScriptMethod[].Address/Name`).
2. On the device: `sudo perf probe -x /roms/ports/<p>/lib/libil2cpp.so -a 0x<RVA>` (the RVA works as the file offset;
   confirm with a probe on a known-hot method, e.g. `InControl.PlayerAction$$UpdateBindings`).
3. Count: `sudo perf stat -e 'probe_libil2cpp:*' -p <pid> -- sleep 4`. Zero on all the game's `MoveNext` and on
   `UnityEngine.WaitUntil$$get_keepWaiting` = nobody is checking anything: waiting on a callback/Task that never returns.
4. Sequence: probes on all methods of the classes on the path (TitleController, SaveManager, SceneLoader…) + all the game's
   `MoveNext`; `perf record -e 'probe_libil2cpp:*' -p <pid>`; `perf script -F time,event` and map back.
   The last method before the silence shows where it stopped.
5. Arguments: `name=0x<RVA> m0=+20(%x1):x64 m1=+28(%x1):x64 …` reads the start of a `System.String` (UTF-16 from
   +0x14) passed in x1 (x0 for static, x2 for the 2nd instance argument). On `System.Exception` constructors it gives the
   message of each exception, with `-g --call-graph fp` the stack (base = probe address − RVA).

## Cautions
- 540 probes make the game visibly slow; 14–42 do not.
- Always `sudo perf probe -d 'probe_libil2cpp:*'` at the end; a script killed midway leaves the probes installed.
- `perf record` only writes to disk at the end; to peek, end the target process (`-p` ends with it).
- Disassembly: `llvm-objdump -d --start-address --stop-address` in WSL + `bl` names from `script.json`.

## Source
`<ports>/dredge/STATUS.md` ("Tools of this investigation"), scripts `scripts/rec2.sh`, `rec3.sh`, `up6.sh`.
