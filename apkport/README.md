# apkport

Command-line tool to port Android games (APK) to Linux ARM handhelds with RK3326, RK3562 or RK3566 (dArkOS
and other firmwares with PortMaster). Built to be driven by an AI: every command has JSON output, and the
agent guide is in [AGENTS.md](AGENTS.md).

It only needs Python 3.8+. It includes no game and no loader.

## What it does

| command | purpose |
|---|---|
| `analyze` | reads the APK/XAPK: engine, ABIs, manifest, libraries, middleware, Java dependencies, blockers |
| `plan` | picks the route (Unity, GameMaker, Godot, LOVE, `.so` loader) and lists the steps for the console |
| `scaffold` | generates the port in the PortMaster layout, with install from the player's APK |
| `config` | changes resolution, scale, FPS, quality, Mali and rotation in `conf/apkport.ini` |
| `validate` | checks the PortMaster rules, scripts, binary architecture and glibc, and whether a game file is present |
| `pack` | builds the port `.zip` |
| `doctor` | reads the device's `log.txt` and points to the cause and fix |
| `devices`, `routes` | console profiles and details of each route |

## Example

```sh
python -m apkport plan mygame.apk --device rk3562
python -m apkport scaffold mygame.apk --out work --name mygame --title "My Game" \
       --device rk3562 --runtime-dir ~/runtimes/unity
python -m apkport config work/mygame render.scale=0.75 quality.level=low
python -m apkport validate work/mygame && python -m apkport pack work/mygame
```

On the device: unzip into `ports/`, copy your APK to `ports/mygame/gamedata/` and open the game. If
something fails, bring `ports/mygame/log.txt` and run `python -m apkport doctor log.txt`.

## Limits

- The tool orchestrates; whatever runs the game is each route's backend, which you have to obtain (links in
  AGENTS.md). Native games with no known engine require writing a loader in C.
- Resolution and quality only change where the backend allows it; the table is in AGENTS.md and in the README
  of each generated port.
- libGDX, Flutter, HTML5, RPG Maker MV, AIR and Java-only games have no route from the APK.
- Only original, unmodified APKs supplied by the user are accepted. PairIP-protected builds, repacked or
  modified APKs and subscription/account gates stop the route (`blocked` plan); the tool has no option to
  work around them. Ask the publisher for an unprotected build.
- Tested with real APKs (LOVE 11.5, Shattered Pixel Dungeon) and synthetic APKs of each engine, and the
  generated launcher was run on a simulated PortMaster. No port was tested on a console.
