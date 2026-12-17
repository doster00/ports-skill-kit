# Ports for Linux ARM handhelds — guide for any coding agent (Claude, Codex, others)

Root: the folder of this file (every path is relative to it). Reply in the user's language.
Matching skill: `skills/ports/SKILL.md` (installed by `install.py`). Credits: `CREDITS.md`.

Users ask in one of three ways. Identify which one and follow the recipe; do not ask for details the base already answers.

## 1. "Create the port of game X"

1. **Find the game** where the user says (Steam/GOG folder, Downloads). Never download a game, APK, key or firmware.
2. **Licensing gate.** The game must be an original, unmodified copy the user owns. PairIP, a modified/repacked/"patched"
   APK, subscription or account gates, Play Integrity, DRM or online activation stop the route: explain and ask for an
   unprotected build from the publisher (`port-knowledge/entries/protection-and-licensing.md`).
3. **Evaluated before?** Look the name up in `port-knowledge/PORTS.md` (your own catalog) and, if possible, a finished
   third-party port (PortMaster, NextOS). Verdict "not viable": read the reason and continue only if something changed.
4. **Identify engine and build** (read only): Unity (version in `globalgamemanagers`/`*_Data`, Mono = `Managed/*.dll`,
   IL2CPP = `GameAssembly.dll` + `global-metadata.dat`), GameMaker (`data.win`: has CODE/VARI/FUNC = VM; without = YYC),
   Godot (`.pck`), LÖVE, Defold, Clickteam, RenPy, Switch (the user's own dump: `tools/switch/swpkg.py`), native (`.exe` imports).
   Check whether a Linux, macOS arm64, Android or Switch build of the same game exists.
5. **Choose the route** in `port-knowledge/ROUTES.md`. APK: `apkport/AGENTS.md`. PC Unity: pmunity.
6. **Create the port folder** with `python port-template/new-port.py <folder>/<short-name>` and record the verdict in `STATUS.md`.
7. **Target device** by RAM and screen (`port-knowledge/DEVICES.md`). With no device given, use the user's device with the most RAM and say which.
8. Build, package without game data, test on the device (`port-knowledge/DEVICE-TESTING.md`), ask for visual confirmation,
   update `STATUS.md`, `PORTS.md` and, if you learned something general, an entry of the base.

## 2. "Fix problem X in port Y"

1. Find Y in `port-knowledge/PORTS.md` and read the `AGENTS.md`/`STATUS.md` in the port folder.
2. Look the symptom up in `port-knowledge/INDEX.md` and open only the relevant entry.
3. One hypothesis and one test that tells it apart at a time. Keep the original (`.orig`/`.before-*`) before replacing any file.
4. Update the state with what was measured; publish the lesson in `port-knowledge/` if it serves another port.

## 3. Firmware

This kit is about games. For kernel, DTB, services and bootloader use your firmware's documentation; keep the original
and write down the rollback before changing anything in the system.

## Rules that always apply

- **Game data is never distributed** (APK, OBB, ISO, `data.win`, `game.droid`, `libil2cpp.so`, assets, saves).
- **Original copies only; never work around protection**: licensing, DRM, subscription/account gates, integrity checks,
  online activation. Modified or repacked copies are refused. Stop and explain.
- **Do not invent success.** Keep apart: local validation / ran on the device / image confirmed / sound / controls.
  A live process, audio or a frame counter does not prove an image.
- **The device belongs to the user.** Warn before stopping EmulationStation or killing a game; restore only what you changed.
- **Never print credentials** nor write them to files.
- Windows: do not rewrite text with PowerShell 5.1 `Get-Content`/`Set-Content`; `.sh` files always with LF.
- Record hash/commit, configuration, result and evidence of each experiment. Do not repeat a discarded test.
- **Third-party code**: respect its license and credit the author in the package and in `CREDITS.md`.

## Map

| Path | Purpose |
|---|---|
| `port-knowledge/PORTS.md` | your catalog of evaluated games: route, device, state (starts empty) |
| `port-knowledge/ROUTES.md` | engine → route → tool; what is not viable and why |
| `port-knowledge/DEVICES.md` | devices (SoC, RAM, screen, GPU, quirks) |
| `port-knowledge/DEVICE-TESTING.md` | testing over SSH without getting in the way: stopping ES, capture, logs, volume, input injection |
| `port-knowledge/INDEX.md` + `entries/` | lessons by symptom |
| `port-template/` | new project generator |
| `tools/` | shared tools (`tools/README.md`) |
| `apkport/`, `extras/` | apkport, portgen, forceclose |
| `skills/ports/` | the skill |
