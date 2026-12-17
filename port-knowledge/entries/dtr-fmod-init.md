# dtr/unity6-gles3 loader: FMOD without constructors, banks and short[] output

Origin: a Unity 2022.3 IL2CPP APK on the RG43H, 2026-12-16.

## FMOD crashes in FMOD_Memory_GetStats / FMOD_System_Create (address 0x38/0x70)
- Cause: `nx_load` + `nx_relocate` do not run `.init_array`; libfmod 2.02's constructor creates `gGlobal->memPool` (+432).
- The adapter now runs the libfmod/libfmodstudio constructors after relocating (log `[dtr/init] ... N constructors`;
  disable with `DTR_NO_FMOD_INIT=1`). Base = start − mapping offset in `/proc/self/maps`; `DT_INIT_ARRAY` read from the file.
- Libs from `DTR_LOAD_LIBS` still get no constructors (careful when extending: mod libs fire patch threads).

## FMOD with no sound, no bank loaded (FMODUnity with AndroidUseOBB)
- Symptom: FMOD opens the SDL output, but no `[dtr/fmod] LoadBankFile` appears. `FMODUnity.Settings.AndroidUseOBB` true makes
  `RuntimeManager.LoadBank` use `loadFromWeb` (UnityWebRequest on `jar:file://…!/assets/`), which fails silently.
- Fix: `DTR_PATCH=libil2cpp.so:0xRVA=14000013` replaces the `cbz w8` (after `ldrb w8,[x0,#0xCB]`) with a `b` to the
  `loadBankFile` branch; the adapter's LoadBankFile hook now also redirects `…!/assets/X` to `<port>/assets/X`.
  Find the RVA by disassembling `FMODUnity.RuntimeManager.LoadBank(string,bool,string)` (it changes from game to game).
- `DTR_PATCH=lib.so:0xRVA=HEX32[,...]`: writes a 32-bit instruction into a lib in the `lib/` folder (base from /proc/self/maps).

## New FMOD 2.02: AudioDevice.write([SI)V (short[])
- The adapter only recognized `write([BI)V`; with `([SI)V` the mixer wrote to the fake AudioTrack (silent). It now accepts both
  (`n` in samples). The fake JNI does **not** implement `GetShortArrayElements` (186: returns pointers → loud noise/"stuck");
  use `GetShortArrayRegion` (202) into its own buffer. Diagnosis: log `[dtr/audio] peak N` every 5 s and an `audiodump` file
  in the port folder → `audio-dump.raw` (3 s, S16LE).
