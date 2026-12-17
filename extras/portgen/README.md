# portgen

Generates the structure of an Android game port for handhelds running dArkOS (RG52 Mini, RG43V, R36S).
It reads the APKs, detects the engine and version, asks a few questions and builds a folder ready to copy to `/roms/ports`.

Uses only the Python 3 standard library. On Windows, `portgen.cmd` runs it through WSL.

## Usage

```
portgen inspect <apk|folder>            what the APK contains and whether a port can be generated
portgen new <apk|folder>                asks the questions and generates the port
portgen check <folder>/port             checks scripts, placeholders and required files
portgen pack <folder>/port [out.zip]    zip for distribution, without game files
```

Pass the folder with all the APKs when the game ships as splits.

The port is written to `<--out>/<Name>/port/`, with `<Name>.sh` and the game folder. `<Name>/portgen.json` stores the answers.

## Without questions

For scripts and agents:

```
portgen new <apk|folder> --yes --name "Name" --dev "Studio" --targets rg52,r36s --fps 30 --out <folder>
```

It also accepts `--answers answers.json`, with the keys `name`, `slug`, `dev`, `targets`, `fps` and `load_libs`.
With `--yes`, anything missing uses the default. `--with-apks` copies the APKs into the folder, for personal testing; `pack` never includes them.

Exit codes: `0` success, `1` error or a problem found by `check`, `2` the APK cannot be ported. `inspect --json` gives the full report.

## What it handles

| Game | Template | Loader | Status |
|---|---|---|---|
| Unity 2022+ IL2CPP | `unity` | `unity6-gles3`, with the game package name written in | tested |
| Unity up to 2021 IL2CPP | `unity` | `dtr-loader` | experimental: the package name stored in it is not replaced |
| GameMaker (`libyoyo.so`) | `gamemaker` | GMLoader-Next | generated, not yet tested on a device |

Unity with Mono, 32-bit-only games and other engines are rejected.

## Protections

Only original, unmodified copies supplied by the user are supported. The following block generation:
PairIP, and markers of modified or repacked APKs (file names or libraries that identify a modified copy).
`CHECK_LICENSE` and licensing libraries only produce a warning, because not every game actually uses them.
If the game stops at a license check, stop the port. Nothing in this tool works around licensing, login, subscription or purchase checks.

## After generating

Every port is marked as not tested, in `LEIA-ME.txt` and in `portgen.json`. Update both after testing.

On first launch the screen stays black while the data is extracted.
To diagnose over SSH, run inside the port folder: `DTR_VERBOSE=1 bash ./run-console.sh 0`.

Options through an empty file in the Unity game folder: `fps60`, `cutscenes`, `pro`, `lowmem`, `cursor` (the analog stick moves a pointer and A taps the screen), `shots` (screenshots in `reports/shots`).

## Adapter

`libdtr-adapter.so` is built from `adapter/dtr-adapter.c`, on the device:

```
gcc -w -O2 -fPIC -shared -nostdlib -o libdtr-adapter.so adapter/dtr-adapter.c
```

Useful variables: `DTR_DUMP_INST=Ns.Class` prints the fields of a live object. `DTR_SET_INST=Ns.Class::field=value:delay` writes a field.
`DTR_SHADER_PREFIX=Studio/` replaces the game's own shaders that do not draw.
`DTR_NOOP=Class::Method:nparams` neutralizes a `void` method (it becomes `ret`); in `portgen`, `--noop`. Use it when the game stalls calling a service that
does not exist here: the log shows the same exception every frame and the game drops to a few fps.
The adapter implements `String.getBytes(charset)`, which the loader lacks: without it all PlayerPrefs text comes back empty and the game breaks from the second launch onward (`DTR_NO_STRBYTES=1` turns it off).
`DTR_BOOL_SAFE=1` (in `portgen`, `--bool-safe`) makes `bool.Parse` not throw and logs the text in `[dtr/bool]`. It is a diagnostic, not a fix: it masks the cause.
`--zram 900` grows the system zram during the session and restores the original size on exit. The game may be slow in the first minutes, while cold memory goes to swap.
`--swap-ab` swaps buttons A and B (`ST_SWAP_AB` in the loader). `DTR_KEYTRACE=1` logs the keys the game reads; `DTR_AXISTRACE=1` logs the axes it asks for; `DTR_AXISMAP=from:to,...` answers one axis in place of another (triggers).
`DTR_TEXTURE_LIMIT=N` lowers the resolution of textures with mipmaps (1 = half); 2D games usually have no mipmaps, so measure before counting on it.
`DTR_INPUT_IDS=1` (in `portgen`, `--input-ids`) makes `InputManager.getInputDeviceIds()` return the controllers the loader publishes. Useful for a game with the new Input System
whose controller does not respond: with `ST_JNILOG=1 ST_VERBOSE=1` the log shows `unhandled ...InputManager.getInputDeviceIds()`.
