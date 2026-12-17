# Merged APK above 2 GiB: Unity does not read ZIP64

**Scope:** Unity games from APK through the `portgen` route (`unity6-gles3`/`dtr-loader`), whose `setup.py` builds
`game-assets-merged.apk` with Python's `zipfile`. Applies to any zip Unity opens as `jar:file://…!/assets`.
Found in Dave the Diver (2026-12-14, RG43H, Unity 6000.0.78f1, 3.5 GB APK).

## Symptom
SIGSEGV in `libunity.so` right after `Device Model …` in the log (the `PlayerInitEngineNoGraphics OK` line comes before).
Small fault address (0xb0): Unity reads "Company Name" from PlayerSettings, which came back null because
`assets/bin/Data/data.unity3d` was not found in the APK.

## Cause
`zipfile` uses ZIP64 for every entry with an offset above 2 GiB (`ZIP64_LIMIT = 2**31 - 1`): the 32-bit field
becomes `0xFFFFFFFF` and the real value goes into the 0x0001 extra block, plus a ZIP64 record at the end. Unity's APK reader
does not understand ZIP64, so everything past 2 GiB disappears. In Dave the Diver that was 1,368 of 4,010 entries, including `data.unity3d`.
Android APKs do not use ZIP64 up to 4 GiB: the original had `data.unity3d` at 3.0 GB and worked.

## How to check
```
python3 -c "import zipfile,struct;z=zipfile.ZipFile('game-assets-merged.apk');print(sum(1 for i in z.infolist() if i.header_offset>2**31))"
tail -c 200 game-assets-merged.apk | grep -c -a $'PK\x06\x07'   # 1 = has a ZIP64 locator
```

## Fix (ready)
`drop_zip64()` in `extras/portgen/templates/unity/game/setup.py` (original in `setup.py.before-zip64`).
It rewrites only the central directory with 32-bit fields and removes the 0x0001 block and the ZIP64 records. It only acts if the file is
under 4 GiB. It runs at the end of setup, and `--check` also calls it, so an old install fixes itself in under 1 s,
without extracting again. Tested on a synthetic 2.2 GB zip and on Dave the Diver's 3.46 GB APK.
Ports generated before 2026-12-14 need the new `setup.py` (replace the `@@…@@` as portgen does).

## Limit
Above 4 GiB, not even Android accepts an APK. If the assets add up to more than 4 GiB, they would have to be split across more than one
zip (Unity accepts separate OBB/asset packs), which has not been done yet.
