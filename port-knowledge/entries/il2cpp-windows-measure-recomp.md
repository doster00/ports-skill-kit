# Measuring a Windows IL2CPP Unity game for static recompilation

Scope: a PC-only Unity IL2CPP game (GameAssembly.dll), when you want to evaluate a route **without emulation**
(translate only the generated code to ARM, build `libil2cpp` from the Editor's source and use the Android `libunity.so` of the same version).
First case: Gestalt: Steam & Cinder (2026-12-14, `<ports>/gestalt/STATUS.md`).

## What was learned

- **MSVC puts the generated code in its own PE section called `il2cpp`**; `.text` holds only runtime + CRT
  (Gestalt: 28 MB vs 2.3 MB). The "translate × recompile from source" boundary comes ready-made.
- All Windows imports (kernel32, ws2_32, ole32, baselib.dll…) belong to the runtime → they disappear with the source-built libil2cpp.
- The point of contact with the engine is the **icalls** (`UnityEngine.X::method(...)` strings in `.rdata`) and the `il2cpp_*` exports.
- A 32-bit x86 build pairs with Android **armv7** (same pointer size → same object layout); x64 pairs with arm64.
- Measurable risks: functions with `fs:` (MSVC x86 SEH, try/catch), indirect `jmp` (switch tables), x87.

## Tools

- `tools/recomp/il2cppdumper/bin/Il2CppDumper.dll` was built for .NET 7; with only .NET 11 installed run
  `DOTNET_ROLL_FORWARD=Major dotnet Il2CppDumper.dll GameAssembly.dll global-metadata.dat OUTPUT` (the "ReadKey" error at the end is harmless).
- Ready-made scripts (copy and adapt): `<ports>/gestalt/experiments/medir_codigo.py`
  (sections, imports, icalls, per-function disassembly with capstone, KB per assembly via `dump.cs`)
  and `medir_assets.py` (UnityPy: textures by format and RGBA32 equivalent, shaders by platform, audio).
- `python -I` hides the user-site packages (capstone, UnityPy) → use `python -P` with the scripts in a folder of ours.

## To evaluate assets

- Mali has no BC/DXT: count what is in DXT/BC (only that needs conversion). RGBA32 works as is, but weighs RAM.
- `d3d11`-only shaders: separate those with public source (Built-in, PostProcessing v2, TMP, UI Extensions…) — they recompile in the Editor for
  GLES3 — from those of a paid asset without source, which need DXBC→GLSL ES.
- Add the `.resS` of the most expensive scene's `sharedassetsN` + the residents to estimate the GPU texture peak.
