# A package that works here and fails on another firmware or in someone else's hands: delivery checklist

- **Scope:** the Mega guide (PC → ARM Linux, rev. 2026-11-17; R36S, RG351P; ArkOS4Clone, dArkOS and variants, AmberELEC,
  muOS, ROCKNIX, Knulli). Applies to any port that will go to someone else. Complements the rules in the hub's `AGENTS.md`,
  such as BYO-DATA, doster00 credit and not bypassing protection.
- **Game files (non-negotiable):** the package must **never include game files** (no APK, OBB, ISO, `data.win`, assets, saves).
  The game must be an **original, unmodified copy supplied by the user**; the package ships only our structure
  (launcher, adapter, config, docs) and the user imports their own copy.
- **How to recognize the problems:** "no log appears", the game hangs on exit on muOS, a helper breaks with `LD_LIBRARY_PATH`, the
  `/roms2/ports` path is not found, the new version loses the save, or the README promises an option that does not exist.
- **Launcher and environment:**
  - Find the folder from the script itself, without hardcoding `/roms/ports` (`/roms2/ports`, `/mnt/mmc/ports` also exist).
    Quote paths.
  - `LD_LIBRARY_PATH` and private libraries only on the game invocation. Review the environment after PortMaster's `control.txt`.
  - Do not bundle your own SDL2 or replace system libraries. Ship a private lib only when the need is demonstrated.
  - No `/dev/shm` and no symlinks on the card (see `exfat-sd-card.md`).
  - Swap or zram cannot be a requirement (see `memory-1gb.md`).
- **Panel orientation (mandatory in every port, rule of 2026-12-15):** the RG52 Mini has a DSI panel in **portrait
  720x1280**; other devices (RG43H, R36S) are landscape. A launcher tested only on the RG43H comes out **upright on the RG52**
  (Torchlight 1, 2026-12-15). Before delivering, answer in writing in the port's `STATUS.md`:
  1. How does the game present? System SDL2 and Vulkan with the `VK_LAYER_DARKOS_rotate` layer rotate by themselves;
     **static SDL3/kmsdrm, own EGL/GBM, direct DRM and an own Vulkan front do NOT rotate**.
  2. If it does not rotate: the launcher detects a portrait panel (DRM mode with height > width, or `DISPLAY_HEIGHT > DISPLAY_WIDTH`
     before PortMaster's swap) and applies the route's rotation: `rg52rot.so` (LD_PRELOAD, SDL3/EGL+GLES; use the
     corrected NSMBW copy), the DRM preload (NFS Carbon) or `front_rot` (Vulkan, Absolum) —
     see `rg52mini-sdl3-kmsdrm-rotation.md`. On a landscape device the launcher changes nothing.
  3. Without an RG52 to test on: write "RG52 not tested (orientation)" in the README and `STATUS.md`, never "works on the RG52".
- **Exit (SELECT+START in both orders):** request a normal exit, wait with a deadline, force only the right PID, end the
  run's helpers, release audio and video, restore only what the launcher changed and return to the menu. `DL_GAME_EXIT=0` only
  proves the process returned: the device can still hang during cleanup. Log markers before and after each step.
  Avoid generic `pkill`. See `select-start-exit.md`.
- **Audio:** discover the card instead of assuming `hw:0,0`. On muOS there were cases of stopping PipeWire/WirePlumber and using
  ALSA, restoring on exit. Test the physical volume buttons with the game open.
- **Data and saves:** the import goes to a temporary area, rejects `..` and absolute paths, validates, preserves saves
  and only then promotes. An old extraction marker can prevent corrected resources from being regenerated: migrate.
- **Package:**
  - Documentation inside the port folder (`README-LEIAME.txt`) and a single cumulative `changelog.txt`, no per-tweak notes.
  - Up to 3 rotated logs, no per-frame counter.
  - `config.txt` with only implemented options, read by a restricted parser (never `source`).
  - `Game-testNN.zip` and `Game-testNN-source.zip` separate, with the same version.
- **Reporting:** in the README, separate what was confirmed on the device, what was reported and what is pending. Starting
  on one firmware does not prove the others. Tester patch: compare the inventory and hashes before integrating.
- **Source:** `../ref/mega-guia-compat-pc-arm-linux.md` (sections 3, 6, 10, 11, 15, 16, 19, 20).
