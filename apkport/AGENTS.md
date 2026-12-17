# apkport: instructions for AI agents

You are porting an Android game (APK) to a Linux ARM handheld (RK3326, RK3562, RK3566; dArkOS, ArkOS,
ROCKNIX, muOS and others with PortMaster). `apkport` is the entry point: it inventories the APK, picks the
route, generates the port in the PortMaster layout, validates it and diagnoses logs. It is **not** a loader:
whatever runs the game is the route's backend (table below).

Every command accepts `--json` and returns a single object on stdout. On error: `{"error": "...", "type": "..."}`
and a non-zero exit code. Only Python 3.8+ is needed (no dependencies).

## Automatic flow (v2)

apkport calls the generators that already exist (portgen, pmunity) as backends, installs on the console over
SSH, opens the game, captures the screen and applies the fixes from `data/fixes.json`. Plan and limits are in
[docs/PLANO-V2.md](docs/PLANO-V2.md). Run it on Linux/WSL: it needs `ssh`, `scp` and, with a password, `sshpass`.

```sh
python -m apkport backends <game.apk> --tool portgen=<dir> --tool pmunity=<dir>   # who generates, in order
python -m apkport probe --device-ssh ark@<ip> --password ark                      # what the console has
python -m apkport auto <game.apk> --out work/<game> --device-ssh ark@<ip> --password ark \
       --tool portgen=<dir> --title "Name" --name <slug> --json                   # the whole cycle
python -m apkport generate <game.apk> --out work/<game> --backend portgen-unity --set zram=900   # one generation
python -m apkport try work/<game> --device-ssh ark@<ip> --password ark            # install and open the last one
```

- `auto` stops at the `imagem` level (image). **Open the PNGs in `evidencias/`** (evidence): the image may be
  the APK's setup screen, not the game. Only the user can confirm menu and gameplay; without that, say
  "opens and draws", not "works".
- `sem-imagem` (no image) and `nao-abriu` (did not open) with the process alive or the audio playing do not
  prove video.
- The `suggestions` are human decisions (neutralize a method, `bool_safe`, a game patch): show them to the
  user, do not apply them on your own.
- `deploy` refuses a console folder that apkport did not create (it carries a `.apkport` mark). Do not use
  `--force` unless the user confirms the folder may be deleted.
- Test without a device: `--device-ssh local` with `APKPORT_PORTS_DIR=/tmp/fake-ports`.
- A new fix proven on a game: add it to `data/fixes.json` with `source`, and `auto: true` only if it is safe
  and reversible.

## Manual flow

```sh
python -m apkport analyze <game.apk|.xapk|folder> --json       # 1. inventory (read-only)
python -m apkport plan    <game.apk> --device rk3562 --json    # 2. route, steps, blockers, settings
python -m apkport scaffold <game.apk> --out work/ --name <portname> --title "Name" \
       --device rk3562 --runtime-dir <backend binaries> --json   # 3. generates work/<portname>/
python -m apkport config  work/<portname> render.scale=0.75 quality.level=low --json   # 4. settings
python -m apkport validate work/<portname> --json              # 5. PortMaster rules + ELF + scripts
python -m apkport pack     work/<portname> --json              # 6. work/<portname>.zip (without the game)
python -m apkport doctor   log.txt --symptom sem-som --json    # 7. after testing on the device
```

Read the `status` of `plan` before continuing:

| status | what to do |
|---|---|
| `ready` | follow `steps` in order |
| `needs-work` | `so_loader` route: there is C code to write; follow `steps` and `main_lib.imports_android` from `analyze` |
| `blocked` | **stop** and show `blockers` and `alternatives` to the user. There is no `--force` around a blocker: `scaffold` refuses a blocked plan |

## Protected or modified APKs stop the route

These `analyze` flags are `blocker` level and make the plan `blocked`:

- `pairip`: PairIP protection (`libpairipcore.so`, `com/pairip` in the dex). Not supported, never worked
  around. Ask the user for an unprotected build from the publisher.
- `repack`: the APK carries markers of a modified or repacked build (marker libs, "mod"/"patched"/"cracked"
  in the file name). Only an original, unmodified copy supplied by the user is accepted.
- `subscription-gate`: a streaming-service (subscription/account) extension in a GameMaker EXTN chunk. The
  game depends on an account gate; there is no route.

Other store or license signals (Play Licensing/LVL, `CHECK_LICENSE`, AntiPiracy classes, Google Play
extensions) are warnings: if the game stops at a license or entitlement check, stop the port too and ask for
an unprotected build. `doctor` gives the same advice for its `pairip` signature.

## Routes

| detected engine | route | backend (not included) | effort |
|---|---|---|---|
| Unity (IL2CPP or Mono) | `unity` | portmaster-unity: `ua_host64` / `ua_host` | low |
| GameMaker (VM or YYC) | `gamemaker` | gmloader-next: `gmloadernext.aarch64` + `lib/` | low |
| Godot 2/3/4 | `godot` | PortMaster `frt_*` runtime | low |
| LOVE | `love` | PortMaster `love_11.5` runtime | low |
| NativeActivity, SDL, Cocos2d-x, Unreal, Defold, Solar2D, JNI | `so_loader` | own loader (NextOS base: so_util + shims) | high |
| libGDX, Flutter, HTML5, RPG Maker MV, AIR, Xamarin, Ren'Py, Java only | `unsupported` | none | n/a |

`python -m apkport routes --json` gives, per route, the exact backend commands and what each setting does.

## Resolution and quality settings

They live in `<portname>/<portname>/conf/apkport.ini`; the player edits them on the card, you use
`apkport config`. The launcher reads the file on every launch and exports `APKPORT_*`; each route translates
it for its backend.

| key | values | unity | godot | so_loader | gamemaker / love |
|---|---|---|---|---|---|
| `render.width/height` | `auto`, pixels | `UA_RENDER_SIZE` | `--resolution` | `APKPORT_RENDER_W/H` | no effect |
| `render.scale` | 0.25 to 1.0 | same | same | `APKPORT_RENDER_SCALE` | no effect |
| `render.aspect` | `auto`, `16:9` | `UA_ASPECT` | n/a | adapter | no effect |
| `render.fps` | `auto`, number | `UA_FRAME_RATE` | n/a | `APKPORT_FPS` | no effect |
| `quality.level` | `auto`, `low`, `medium`, `high` | `UA_QUALITY` (MSAA, light and shadow caps) | n/a | `APKPORT_QUALITY` | no effect |
| `quality.texture_scale` | 1, 2, 4 | no effect | n/a | `glTexImage2D` hook (`apkport_cfg.h`) | no effect |
| `display.mali` | `firmware`, `bundled` | all routes | | | |
| `display.rotate` | `auto`, 0, 90, 270 | all routes | | | |
| `display.system_libs` | `auto`, 0, 1 | all routes | | | |

Do not promise the user a setting marked "no effect" on the game's route.

## Rules

1. **Never distribute game files.** APK, OBB, `libil2cpp.so`, `libunity.so`, `libyoyo.so`,
   `global-metadata.dat`, `game.droid`, `.pck`, `game.love` only enter through the player's `gamedata/`.
   `validate` flags them, `pack` leaves them out and refuses a port that contains them (even with `--force`).
2. **Use only the APK the user supplied, and only an original, unmodified copy.** Do not download APKs.
   PairIP, repacked or modified builds, subscription/account gates, Play Integrity, DRM and online
   activation stop the route (see "Protected or modified APKs stop the route" above).
3. **Console profiles are defaults, not measurements.** What counts is the `[apkport]` line of `log.txt` on
   the device (SoC, physical and logical panel, Mali found, armhf, RAM, glibc). Ask the user for that log.
4. **Do not invent success.** A live process or playing audio does not prove video. Without a device log,
   say "not tested". An unknown import becomes a stub with a log line, never an invented success return.
5. **Symlinks only in `/tmp`.** The card is exFAT. Binaries lose `+x`: the launcher runs `chmod`.
6. **glibc <= 2.30** for binaries you build (ArkOS). `validate` warns.
7. **Loader debugging order:** relocations -> constructors -> `JNI_OnLoad` -> create -> first frame -> audio
   -> controls -> saves. Solve one phase at a time, with the log of each attempt.

## Known fixes (use them before investigating)

| symptom | fix |
|---|---|
| Third-party port opens and falls into EGL, or black screen, on RK3562 | `display.mali = firmware`: replaces the bundled `libMali.so` with the firmware one (e.g. `libmali-bifrost-g52-g29p1.so`) |
| Sideways image on the RG52 Mini (720x1280 panel) | `display.rotate = auto` + `display.system_libs = 1`: system glibc/SDL2/ALSA |
| GameMaker crashes while processing the `EXTN` chunk | `"disable_extensions": true` in `gmloader.json` (generated default) |
| GameMaker YYC (`gamemaker.yyc = true`) | skip the texture dump and bytecode patches; do not edit with UndertaleModTool |
| Unity Mono (armeabi-v7a only) on firmware without armhf | `pmunity apk --target arm64 --il2cpp` |
| No sound | `display.system_libs = 1`; `SDL_AUDIODRIVER=alsa` in `port.env` |

`doctor` recognizes these and other signatures in the log. Visual symptoms that do not show up in a log are
passed with `--symptom`: `tela-deitada` (sideways), `tela-preta` (black screen), `sem-som` (no sound),
`sem-controle` (no controls), `ui-desalinhada` (misaligned UI), `lento` (slow).

## What `scaffold` generates

```
<portname>/
  Game Name.sh             launcher (probes the console, reads the ini, installs on 1st run, calls the backend)
  port.json  README.md  gameinfo.xml         PortMaster metadata (screenshot.png is missing)
  PORT_PLAN.json             plan + analysis + `todo` list (not in the zip): your working state
  runtime-src/apkport_cfg.h  so_loader only: reads APKPORT_* and downscales textures
  <portname>/
    conf/apkport.ini         settings
    tools/apkport-env.sh     probe + config (`bash tools/apkport-env.sh --json` on the device)
    tools/setup-from-apk.sh  install from the player's APK; `tools/post-setup.sh` is yours, optional
    gamedata/                the player puts the APK here
    runtime/                 backend binaries (you supply them)
    libs/                    extra libraries of the port
    licenses/                license of each distributed binary
```

After `scaffold`, go through `todo` in the output JSON until it is empty, run `validate`, and only then `pack`.

## Where to get the backends

- portmaster-unity: https://github.com/wild1walker/portmaster-unity (`runtime/build.sh`, `ARCH=arm64`).
  Which Unity generator: follow `plan`. An APK with only `armeabi-v7a` (Mono or IL2CPP) -> pmunity (`ua_host`
  armv7, tag `last-armhf`); IL2CPP with `arm64-v8a` -> portgen (`unity6-gles3` >=2022, `dtr-loader` <=2021),
  pmunity as a fallback. Always pass the whole `.xapk`/`.apks`: the base APK alone does not carry the `.so`
  files. To generate through pmunity use `pmunity port new <name> --data <apk>` and use `apkport` for
  analysis, validation and diagnosis; or copy `ua_host64` into `runtime/` and use the apkport launcher.
- gmloader-next: https://github.com/JohnnyonFlame/gmloader-next
- `.so` loader base (NextOS): https://github.com/OlhaGatito/AI-Port-Arm and https://github.com/NextOs-Ports
- Godot/LOVE runtimes: downloaded by PortMaster itself on the device.

Read the license of each one before redistributing binaries.
