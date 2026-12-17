# apkport v2: from APK to tested port

Goal: `apkport auto <game.apk> --device <ssh>` reads the APK, picks the backend, generates the port,
installs it on the console, opens it, reads the result, applies the known fixes and tries again. At the end
it delivers a report: "ran with these settings" or "stopped here, with this log, and this is new".

It is not a guaranteed automatic port. It is automated trial and error, with a catalog of fixes that grows
with every game.

## Where each piece comes from

| Piece | Today | In v2 |
|---|---|---|
| APK inventory | apkport `analyze` + portgen `inspect` (blockers, dex signatures, Burst, OBB) | one, with the NextOS runtime families |
| Unity IL2CPP 2022+ | portgen, `unity6-gles3` template (tested on the RG52) | `portgen-unity` backend |
| Unity IL2CPP up to 2021 | portgen, `dtr-loader` (experimental) | `portgen-unity` backend, after pmunity |
| Unity Mono / APK in general | pmunity route D (`pmunity apk`, armhf/arm64, Mono->IL2CPP) | `pmunity-apk` backend |
| GameMaker VM | portgen, `gamemaker` template (gmloader-next) | `portgen-gamemaker` backend |
| Godot, LOVE | apkport, PortMaster runtimes | unchanged |
| Launcher, ini, probe, `gamedata/`, validate, pack | apkport | unchanged, with APK identity by content |
| Log diagnosis | apkport `doctor` | becomes the `data/fixes.json` catalog |
| On-device cycle | does not exist | `deploy`, `run`, `auto` |

## Routes and backends, in order of attempt

| Inventory | 1st attempt | then |
|---|---|---|
| Unity IL2CPP >= 2022, arm64 | portgen `unity6-gles3` | pmunity apk arm64 |
| Unity IL2CPP <= 2021, arm64 | pmunity apk arm64 | portgen `dtr-loader` |
| Unity Mono (armeabi-v7a) | pmunity apk armhf (needs an armhf userland) | pmunity `--il2cpp` (arm64) |
| GameMaker VM | portgen gamemaker | n/a |
| GameMaker YYC | blocked (no bytecode) | n/a |
| Godot / LOVE | PortMaster runtime | n/a |
| Mono Android (Xamarin/MonoGame), Ren'Py, Haxe/Lime, Cocos2d-x, native | no automatic backend: the report says it needs its own loader and points to a reference (the NextOS port of the same game or engine, if there is one) | n/a |
| libGDX, Flutter, HTML5, Java only | no route | n/a |
| Any protected or modified APK (PairIP, repack markers, subscription/account gate) | stops: no backend is tried | n/a |

## The on-device cycle (`auto`)

1. `deploy`: copies the port to `ports/` and the APK to `gamedata/` over SSH. Writes nothing outside the
   port folder.
2. `run`: opens through the launcher with a time limit, and while it runs collects `log.txt`, memory, whether
   the process is still alive and a screenshot.
3. Classifies the attempt into levels (the level names are machine values and stay in Portuguese):
   - `nao-abriu` (did not open): the process died before creating the window.
   - `sem-imagem` (no image): the process is alive, but the capture is black.
   - `imagem` (image): the capture shows something.
   - `menu` and `jogavel` (playable): only you confirm these.

   A live process or playing audio does not count as an image.
4. `doctor` looks in the log for the `fixes.json` signatures. If one matches, it applies the setting and goes
   back to step 2. If none match, it moves to the next backend. If there is no next one, it stops and reports.
5. Each attempt is recorded in `PORT_PLAN.json` (backend, settings, level, log excerpt).

## Catalogs

- `data/fixes.json`: signature -> setting, with the port that proved the fix. The seed comes from ports
  already done: `--noop` on a Google Play service that throws an exception every frame, `bool-safe`,
  `lowmem` + zram, `swap-ab`, firmware Mali, rotation, system libs, PlayerPrefs `getBytes`...
- `data/references.json`: games already ported (ours, NextOS's and the pmunity `games.md`), with engine,
  version and settings. It serves for "the same Unity version already ran with X".

## What we learned from NextOS

- Identify the APK by content (package, version, hash of the main libs), not by file name.
- Separate evidence levels: built, opened, image, menu, playable. Only claim what was seen.
- Decide by what was measured on the device (SoC, GLES, armhf, RAM), not by the model name.
- Audit every ELF in the package (glibc <= 2.30, `PT_INTERP`, ABI) before delivering. apkport already does this.
- Universal means one common architecture. What is specific to a game stays in that game's adapter, and is
  off by default.

## Phases

1. **Merge**: one inventory and the `portgen-unity` and `portgen-gamemaker` backends inside apkport.
   portgen keeps working on its own until v2 is tested.
2. **SSH cycle**: `deploy`, `run` and the levels.
3. **Catalogs**: `fixes.json` and `references.json`, and `doctor` applying fixes.
4. **pmunity**: the `pmunity-apk` backend (route D), calling the user's pmunity.
5. **Real test** with a game already ported by hand, to compare with the known result.

## Limits

- No game goes into git or into the zip (APK, OBB, `libil2cpp.so`, `game.droid`...).
- PairIP, repack markers, subscription/account gates and Play license checks that block the game stop the route: the tool does not
  work around any of them, and `auto` tries no backend for such an APK. The remedy is an unprotected,
  unmodified build from the publisher.
- Game-specific fixes (assembly patch, Cecil, shader) do not become automatic rules. They go into
  `references.json` as a reference for a human.
