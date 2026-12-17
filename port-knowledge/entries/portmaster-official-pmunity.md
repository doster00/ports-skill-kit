# Official PortMaster port via pmunity: the pattern of wild1walker's ports

Source: official PortMaster zips `cuphead.zip` (version 2026.11.01.2) and `hollowknight.zip`, only read on 2026-12-15.
Author: **wild1walker** (pmunity, MIT). Use as a template and give credit; do not copy game data.

## What they show is accepted in PortMaster

- **Unity runtime in the zip:** the donor APKs (`donor/donor-<version>-<mono|il2cpp>-<abi>.apk`) ship in the package. They are
  Unity Personal pong "games"; the justification is in `licenses/LICENSE.unity-donor.txt` (Made-with-Unity,
  Unity terms). Setup never downloads the player. HK checks the player by sha256 (`PLAYER_SHA256` in `setup.env`).
- **Nothing from the game:** `gamedata/PUT_GAME_FILES_HERE.txt`; setup assembles the game on the device and deletes the installers
  (`keep_installers=0` in `setup.txt`).
- **Steam:** there is no stub or emulator. Stores appear only in `port.json`/README, and the README warns "Steam's
  achievements and cloud saves are not available".
- **Game versions:** only the ones the runtime accepts, with the reason. Cuphead accepts **only macOS 1.3.4** ("Windows does
  not work: Direct3D-only shaders"). HK accepts only the Linux version (GOG installer or Steam folder).
  In other words: requiring the Linux or macOS version is accepted.
- **Patching the game:** asmpatch/Cecil runs at setup (`ASMPATCH=...` in `setup.env`); a modified dll is never shipped.

## Package structure

`<Port>.sh` + `<folder>/` with `port.json` (porter, `store`, `availability: "paid"`, `arch: ["aarch64"]`, HK with
`min_glibc: "2.30"`), `gameinfo.xml`, `cover.jpg`, `screenshot.jpg`, **`<folder>.md`** (Notes / Controls / Compile, with a link
to the source code), `version.txt` (Cuphead), `licenses/` with one file per component, `setup/` (static aarch64 `pmu`,
`patchscript`, `setup.env`, `questions.lua`), `setup.txt` (answers for old PortMaster), `port.env` (editable options,
each with `[ -n "${VAR+x}" ] || export`).

## Launcher (what they do)

- `control.txt` → `PORT_32BIT=Y` **before** `mod_${CFW_NAME}.txt` (muOS/ROCKNIX/Knulli get 32-bit audio right) → `get_controls`.
- **Two routes:** armhf `ua_host` (mono-armv7 donor) and **`ua_host64`** (il2cpp-arm64 donor + aarch64 Mono in
  `setup/mono64/`) for firmware without armhf. Once assembled, the route is fixed (`.setup_done`/`.setup_done64`, `gamedata/.setup*`).
  HK requires armhf with glibc ≥ 2.35 for the 32-bit route. That is why `port.json` says only `aarch64`, without `reqs: armhf`.
- Setup through PortMaster's `utils/patcher.txt` (`PATCHER_FILE/GAME/TIME/QUESTIONS`), resumable step by step
  (`mark`), fails with `PATCH_FAIL_MSG:`; `pm_show_error`/`pm_message` on error.
- System changes only **temporary and reverted**: `/dev/vpu_service` opened to the video group with a `trap` that restores it;
  CPU in `performance` only during setup (`cpu.txt`: saves and restores, backs off near the critical temperature);
  inhibits muOS idle mode via muOS's own `/run/muos/idle_game_inhibit`. No zram, swap or volume changes.
- `$GPTOKEYB`/`$GPTOKEYB2` only for the exit key; the pad goes to the game as `UA_PAD_NAME="Xbox Wireless Controller"`.
  muOS in the Retro layout: HK swaps A/B and X/Y back in `SDL_GAMECONTROLLERCONFIG`.
- dArkOS with kernel < 5.6 (RK3326): 32-bit audio goes through the 64-bit `aplay` (`ANDROID_SLES_OUTPUT=pipe`), in Cuphead.
- First-run questions (`questions.lua`, which reads `DISPLAY_WIDTH/HEIGHT`): texture quality, aspect ratio (only where
  the screen is not 16:9), button letters; answers in `aspect.txt`/`buttons.txt`, editable later.
- `log.txt` via `tee` with a header (version, CFW, device, screen, route). The README says which CFWs it was tested on.

## How to apply this to our pmunity ports

Monster Sanctuary (2026-12-15): the zip already follows the model (donor, `pmu`, patcher, `licenses/`), but it lacks:
the 64-bit route (`ua_host64` + il2cpp-arm64 2018.4.30f1 donor + mono64; today it refuses a system without armhf and `port.json`
asks for `reqs: armhf`), `store` and `availability: paid`, `cover.jpg`/`screenshot.jpg`, `monstersanctuary.md` in place of the
README, `questions.lua` (aspect, buttons), `PORT_32BIT` before the mod, `min_glibc`, tests on more CFWs, a traceable release `pmu`/`ua_host`
and `cp15fix.so` (Arch-R) with source and license. The same list applies to Moonlighter, Haiku, GK.
