# Public port sources (beyond the kit)

Survey of 2026-12-10. Use these sources starting from the official projects.

## PortMaster-New — https://github.com/PortsMaster/PortMaster-New

Official PortMaster repository, public, MIT, 1,500+ ports, one per folder in
`ports/`, with `runtimes/` and `tools/`.

- Official port pattern: `port.json`, `README.md`, `gameinfo.xml`, 640x480
  screenshot, capitalized `.sh` launcher, port folder with `licenses/` (one file
  per component), no symlinks, `gptokeyb2` with `.ini` for controller mapping.
- Tools: `tools/pmsetup.sh` (clones only the port folder + `tools/` +
  `releases/`), `tools/build_release.py --quick-build <port>` (generates the
  test zip in `releases/`), `tools/build_data.py` (splits files > 90 MB into
  50 MB parts).
- Contribution rules (`CONTRIBUTING.md`): only distribute what may be
  redistributed; commercial game data never goes in the package, the player copies
  their own; name exactly one legitimate source in `port.json`/README;
  base the port on a recently merged port of the same type, not a generic template;
  documented testing is mandatory, on several CFWs (AmberELEC, dArkOS, muOS,
  ROCKNIX, Knulli), with 640x480 mandatory; an AI assistant must read the repo's
  `AGENTS.md` before writing, and the author is responsible for every line
  submitted.

## RHH-Ports — https://github.com/JeodC/RHH-Ports

Public personal collection, MIT (wrappers only; third-party assets and tools
keep their own licenses), Linux arm64 ports that require the PortMaster
Framework.

- The capability requirements field in `port.json` — `hires`, `!lowres`,
  `power`, `opengl`, `vulkan`, `wide`, `analog_#`, `!arkos` (does not run on ArkOS
  because of old glibc) — the agent must read **before** promising that a port runs
  on a console.
- Runtimes as squashfs in `runtimes/`, to install in `PortMaster/libs` on the
  device; install via the frontend site, Pharos, or by adding
  `010_rhh.source.json` to `PortMaster/config/`; use the BETA branch of the
  PortMaster app to get the newest tools; the `unreleased/` folder shows
  ports in progress; problems should be opened as an issue in the repo itself,
  not in the PortMaster community.

## NextOs-Ports — https://github.com/NextOs-Ports/nextos-universal-ports

Official NextOS Ports catalog, public, created 2026-09-14, BYO-data model
(data from the player's own copy of the game).

- Catalog by source platform (`ports-android`, `ports-ios`,
  `ports-vita`, `ports-ps2`, `ports-gamecube`, `ports-wii`, `ports-switch`,
  `ports-pc`, `ports-web`), compatibility ZIPs in Releases with SHA-256
  when available, `NXExtract` to prepare local data, a JSON catalog
  for integration, a per-game guide with requirements and verified devices, and
  support on Discord `#port-help` (state game, port version, device,
  firmware and log).
- **Provenance of the adapter/runtime code: NOT CONFIRMED.** What the
  pages read show: the repo distributes catalog, guides and port ZIPs;
  `tools/` is only BYO-data extraction/installation; `ports-switch/` is marked
  "coming soon", with no content. The pages read did not show the NextOS
  adapter source (`native/`/`framework/`,
  `loader.c` and headers) published by this project, nor a link to the
  origin repository of that runtime. Still to verify: where the project
  publishes the runtime source (repo, release with source, or provenance
  document), whether the Release ZIPs include the runtime's source/license, and whether
  there is a statement from the author that they distribute that version. **Until then,
  the adapter code stays under the discard rule**, and the agent should create
  the runtime from scratch from public documentation and observed behavior.

## portmaster-unity — https://github.com/wild1walker/portmaster-unity

The author's tool for Unity on PortMaster, public: it runs Unity's Android
player natively on Linux ARM, with no Android/emulator/x86; no Unity or game
file is in the repo: the player brings their own copy, and the player comes
in the port's `donor/`.

- Current routes: `mono-arm64`, `il2cpp-arm64`, `apk`, `box64`; aarch64 only
  (the 32-bit armhf route was removed on 2026-11-28, tag `last-armhf`); the first
  run does the conversion on the device (`patchlog.txt`/`log.txt`).
- Measured results: Cuphead 55–60 fps; Hollow Knight on Unity 6000, 32–34 fps
  with 1 GB tight.
- Measured warnings: BC/DXT textures grow a lot in RAM and should be converted
  to ASTC; FMOD sound is silent without the ARM lib for the game's version;
  Wwise via `wwplay`; pointer mode and on-screen keyboard for menus/mouse: D-pad moves, A
  types, B deletes, X space, Y shift, Start confirms, Select cancels.
- Compatibility by version in `docs/compat/games.md`.

## PortMaster FAQ — https://portmaster.games/contribute/

Ways to contribute: port games (Love2D, GameMaker and others), improve the GUI
(themes, translations), write documentation, help on Discord; start small
(fix an error, test a port), read the engine and packaging guides
before porting, and ask on Discord before starting something doubtful.
