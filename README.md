# Ports kit for Linux ARM handhelds (skill + knowledge base + tools)

A skill for coding agents (Claude Code, Codex or any agent that reads `AGENTS.md`) that creates and diagnoses ports of
Android, PC, Switch and GameMaker/Unity games to Linux ARM handhelds (R36S, RG43H, RG43V, RG52 Mini and similar, running
dArkOS/ArkOS and PortMaster). It ships with the knowledge base the skill consults and the tools it tells the agent to use.

Author: **doster00**. License: code GPL-3.0-or-later, texts CC BY-SA 4.0 ([LICENSES.md](LICENSES.md)). Third-party tools
and projects mentioned here are credited in [CREDITS.md](CREDITS.md).

Built on 2026-12-17 from the author's working base. Paths are relative; `<ports>/<game>` refers to one of the author's port
folders, which are not included (the entries explain what matters without them).

## Intended use

For porting games **you own**, from original, unmodified copies, to a device you own. The agent refuses protected or
modified copies (PairIP, repacks, "patched" APKs, subscription/account gates, DRM, online activation) and never downloads
games, APKs, keys or firmware. Ports produced with it ship only your own scripts and code, never game files.

## Contents

| Folder | Content |
|---|---|
| `AGENTS.md` | router: three recipes ("create the port of X", "fix X in port Y", "on the firmware, I need Y") and fixed rules |
| `skills/ports/` | the skill (`SKILL.md` + `references/performance.md`) |
| `port-knowledge/` | `INDEX.md` (symptom → entry), `ROUTES.md` (engine → route), `DEVICES.md`, `DEVICE-TESTING.md`, `PORTS.md` (your catalog, starts empty), `entries/` (lessons) |
| `port-template/` | `new-port.py`: creates a new port folder (`AGENTS.md`, `STATUS.md`, `experiments/`) |
| `tools/` | Switch and recompilation triage, device data collection, Select+Start, frame summaries, captures, Vulkan memory ([tools/README.md](tools/README.md)) |
| `apkport/` | analyzes an APK, chooses the route, generates and tests the port ([apkport/README.md](apkport/README.md)) |
| `extras/portgen`, `extras/forceclose` | Unity/GameMaker port generator; close a stuck game with START+L3 |

Not included: games, APKs, game data, keys, firmware images, third-party binaries, third-party guides (only the index in
`port-knowledge/ref/README.md`) and the author's ports.

## Install

Requirements: Python 3.10+ on the PC; for building, WSL/Linux with clang or a gcc cross compiler for aarch64/armhf; SSH access to the device.

```
python install.py            # Claude Code (~/.claude/skills/ports) and Codex (~/.codex/skills/ports), if present
python install.py --claude   # only one of them
python install.py --codex
```

The installer copies `skills/ports` and writes this kit's absolute path into it (the skill reads the base from here). If
you move the kit, run it again. Other agents: point them to `AGENTS.md` at the kit root.

## Use

Ask in plain language, in one of three ways (`AGENTS.md` turns each into a recipe):

- "Create the port of game X" (say where the game is and which device). The agent checks the copy, identifies engine and
  build, looks the game up in `PORTS.md`, chooses the route in `ROUTES.md`, creates the folder with
  `port-template/new-port.py` and works phase by phase.
- "Fix problem X in port Y". It looks the symptom up in `port-knowledge/INDEX.md` before testing.
- "On device X, I need Y" (firmware). This kit covers games only; for firmware use your system's documentation.

In Claude Code the skill also opens with `/ports <request>`.

Standalone tools (no agent):

```
python tools/switch/swpkg.py nso main --imports          # NSO triage
python tools/handheld/handheld.py --help                 # device data collection
python tools/device/framesum.py frames.txt 30 120        # slow frames from UA_FRAME_LOG
python tools/device/raw2png.py cap.rgb 640x480 rgb       # raw capture → PNG
python3 exitwatch.py "$GAMEDIR" mygame.aarch64 &         # in a launcher: Select+Start quits
```

## Rules the kit gives the agent

- Only games and data the user owns and supplies, as original unmodified copies; never download games/APKs, never distribute game data.
- Never work around DRM, licensing, subscription/account gates, integrity checks or online activation.
- Success only with evidence: a screen capture or the user's confirmation; a live process and audio do not prove an image.
- The device belongs to the user: warn before stopping EmulationStation, restore what was changed.

## Disclaimer

Provided as is, without warranty (see LICENSE). Game names and trademarks belong to their owners and are used only to
identify the software discussed. You are responsible for complying with the licenses of the games you own.

## Keeping the base

When a problem solved for one game helps another, the agent writes an entry in `port-knowledge/entries/` (template
`ENTRY.template.md`) and a line in `INDEX.md`. Rules in `port-knowledge/README.md`.
