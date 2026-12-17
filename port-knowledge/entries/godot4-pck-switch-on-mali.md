# Godot 4 game (including the Switch version's pck) on PortMaster's runtime on Mali (GLES3)

- Scope: Primal Planet 1.0.1 (Switch), Godot 4.4.1, RG43H Pro (RK3562, Mali-G52 libmali g29p1, 2 GB), dArkOS, 2026-12-09.
  Project: `<ports>/primalplanet` (STATUS.md, `experiments/2026-12-09-triagem-e-godot.md`).

## Triage: Switch with RomFS = `project.pck` → not an NVN route
- After extracting (NSZ → `tools/switch/nsz2nsp.py` → `nx_extract` with the user's own `prod.keys`), look at the RomFS before the ExeFS: if it is just a `.pck` with
  `GDPC` magic, the game is Godot and the Switch code does not matter. The header gives the exact version (format 2 = Godot 4: `major, minor, patch` in the
  uint32s at 8..19; `flags` bit 0 = encrypted directory). Godot 3 = format 1.
- Check the pck for: encrypted files (per-file flag 1), `.gdextension`/`.so` (native extension = only if a Linux build exists), `.NET`/C# (needs the `.mono` runtime).
  Minimal reader: `<ports>/primalplanet/scripts/pck.py` (`list`, `cat`); identifiers and strings of 4.3+ `.gdc` (zstd tokens):
  `scripts/gdc_ids.py`. Project configuration: `project.binary` (ECFG) — inline script in the experiment.
- Applies to any Godot from Switch/PC/Android: the same pck runs on PortMaster's `godot_<version>.squashfs` (PortMaster on dArkOS already ships
  4.2.2…4.7.1 in `/roms/tools/PortMaster/libs`). Use the **exact** version of the pck.

## How to run (GLES3, no Vulkan)
```
westonwrap.sh headless noop kiosk crusty_x11egl \
  godot441.aarch64 --main-pack <pck> --display-driver x11 --rendering-driver opengl3_es --audio-driver ALSA --resolution 1024x768 -f
```
- The project's `mobile` renderer falls back by itself to the compatibility one with `--rendering-driver opengl3_es`. Needs root (seatd/Weston): `GODOT_SILENCE_ROOT_WARNING=1`,
  `XDG_DATA_HOME=<port folder>/conf` so saves do not go to `/root`. `SDL_GAMECONTROLLERCONFIG="$sdl_controllerconfig"` (Godot reads the variable).
- Capture: `kmsgrab` works (crusty presents directly to KMS). FPS: `--print-fps` + `stdbuf -oL` (without it the output is lost when the process is killed).
- The process shows up as `godot441.aarch6` (15-character comm): use that name in `pgrep -x` and in `exitwatch.py`.

## Pitfall: S3TC-only textures → endless loading
- Symptom: eternal "Loading…" screen (at 60 FPS), log with `No loader found for resource:  (expected type: CompressedTexture2D)` followed by the scene/level.
- Cause: `.import` exported with only `path.s3tc=` (`imported_formats: ["s3tc_bptc"]`). Godot uses `path.<feature>` only if `OS.has_feature(feature)`; on Mali
  `s3tc` is false → no path. (The Switch has S3TC; the Switch/PC export may have only s3tc.)
- Fix without re-exporting: rewrite in the pck itself `path.s3tc=` → `path=` with the same size; Godot's GLES3 decompresses BC on the CPU when the GPU lacks it.
  Ready-made script with backup/revert: `<ports>/primalplanet/port/primalplanet/pckfix.py <pck> [--check|--revert]` (the directory MD5 is not checked on load).
- Count first: `<ports>/primalplanet/scripts/pck_imports.py <pck>` (Primal Planet: 165 of 2,849).

## Performance: `override.cfg` next to the pck
- Godot reads `override.cfg` from the `--main-pack` folder. Pixel art with `stretch/mode=canvas_items` draws at the window resolution; with
  `[display] window/stretch/mode="viewport"` it draws at the base (320x180) and scales up. Primal Planet on level 1: ~18 → ~28 FPS, identical image (integer scale).
- After that the limit was the main thread (~85% of an A53, GPU 15% at 300 MHz). See the port's STATUS for `perfmax`.
- RAM: this game preloads 62 characters (~45 s at 1–2 FPS, RSS 1.45 GB) → on the 2 GB the launcher closes ES ([launcher-closes-es](launcher-closes-es.md)).
