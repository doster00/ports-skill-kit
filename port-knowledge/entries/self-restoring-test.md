# A console test that restores itself

## The rule

**Every console test has its own time limit and restores
EmulationStation by itself, on the console, even if SSH or the tunnel
drops.** Never depend on SSH to bring the menu back. A test that leaves
the console on a black screen and needs a button reboot is a wrong test.

## How to do it

- Launch the game detached from SSH (`systemd-run` with `timeout`, or `nohup` +
  `timeout`), with the time limit inside the command that runs on the console.
- ES restoration is guaranteed on the console: a launcher that relaunches ES on
  exit, or a `systemd-run` unit with `ExecStopPost` restarting ES, even on
  error, OOM or timeout. The pattern used in the author's ports is the one from `Olija.sh` /
  Blade Chimera: the launcher relaunches itself via `systemd-run --unit=...` with
  `ExecStopPost=+/bin/systemctl start emulationstation`.
- Verify the restoration **after a clean exit and after a forced timeout**:
  `ps` for ES + `systemctl is-active emulationstation`.
- An empty `keepes` file in the port folder disables the ES close/reopen, if the
  user wants that.
- Back up the configuration before the test and restore it if the test fails or
  ends early. Never overwrite a `.sh` that is running: write to a
  temporary file and `mv`.

## Before changing settings, measure the bottleneck

- **Name the bottleneck with numbers before changing any setting:** time per
  frame and its breakdown (draw/FBO/swap), available RAM, RSS, the thread that
  saturates, temperature.
- **One variable at a time**, in timed tests, with the last stable
  configuration as the baseline. Reject any change that hangs the console, hits the memory
  floor or lowers FPS.
- Check whether the symptom follows a specific scene or overlay before blaming
  resolution, textures or memory: measure that scene alone, at two resolutions.
  Slowness that does not change with resolution is not render cost.
- Stop repeating an adjustment that the measured tests show has no effect, and go
  after the measured cost elsewhere.

## Measured cases (Dec 2026)

- **Dredge (RG43H, portgen):** menu 20.2 fps, town 13-15 fps. Lowering the
  resolution 1024x768 → 640x480 gained no FPS; CPU on performance gave +1.5
  fps; 16-bit textures gained nothing. `perf` showed the wall: CPU cost
  per draw call in the Mali driver (`UnityGfxDeviceW` 42.7% of CPU; game code
  only 3.4%; GPU at 55%, not saturated). Best with config: menu 22.7 fps, town
  ~17 fps (`renderResolution=0` + shadow 0 + `fps60`). Targets of 25 fps
  (initial) and 30 fps (ideal) **were not reached with config**: only fewer draw
  calls per frame or stronger hardware would get there.
- **Blade Chimera (R36S, Switch/OpenGL):** title ~60 fps, gameplay 40-52 fps,
  but the tutorial hint drops to 8-12 fps at both resolutions (640x360 and
  480x270): the cost is game/runtime CPU outside drawing (~90 ms/frame
  outside draw/FBO), not render, textures or RAM. `CC_TEX_HALF=0` makes the font
  legible, but the game closes because of the memory floor even with ES closed;
  960x540 gives ~9 fps and is not viable. Stable configuration: `CC_TEX_HALF=1`,
  640x360.
- **Black screen on a test without its own limit:** on 2026-12-09, a test
  preparation stopped ES and the tunnel dropped: the console stayed on a black screen with nothing
  running and only came back with a button reboot. This is what motivated this rule.
