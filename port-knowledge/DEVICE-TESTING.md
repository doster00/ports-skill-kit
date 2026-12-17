
# Testing on the console over SSH without getting in the way

## A test that restores itself (rule)

**Every test has its own time limit and restores EmulationStation by itself,
on the console itself, even if SSH or the tunnel drops.** Never depend on SSH
to bring the menu back. Launch detached (`systemd-run` with `timeout`),
with the ES restoration guaranteed on the console (a launcher that relaunches ES on exit
or a unit with `ExecStopPost` restarting ES). Verify the restoration after
a clean exit **and** after a forced timeout. An empty `keepes` file in the
port folder turns off the ES close/reopen. Details and measured cases:
`entries/self-restoring-test.md`.

## Measure the bottleneck before changing configuration

Name the bottleneck with numbers (frame time and its breakdown, RAM, RSS, the thread
that saturates, temperature) before changing any setting; one variable at a time,
against the last stable configuration. Slowness that does not change with resolution is
not render cost. See `entries/self-restoring-test.md`.

## Before
- Ask whether the console is free (the user may be playing). Never restart ES without warning.
- From Windows: `plink`/`pscp` (PuTTY) or `paramiko` in Python; from WSL: `ssh`/`sshpass`. Long scripts go in a `.sh` file
  copied to the device and run there. SFTP may not see `/roms`: use `cat > file` over SSH.
- Copying a large game: the user prefers to take the card out and copy from the PC (`EASYROMS` partition, `ports/` folder).

## Running the game
- Stop ES first (`sudo systemctl stop emulationstation`), launch with `setsid nohup bash "<launcher>.sh" >/tmp/x.log 2>&1 </dev/null &`
  and have a **time limit** in the script (it kills the game by itself). At the end: kill the game, `sudo systemctl start emulationstation`,
  `amixer -q sset Master 0` (or `Playback`) and again a few seconds later.
- **Black screen when restarting ES** (RG43H, 2026-12-09): the ES journal shows `Could not queue pageflip: -16` endlessly. Cause: a game in legacy frame-swap mode (drmModePageFlip, e.g. SDL3 with atomic refused) was killed with `kill -9` while a swap was pending, and ES came up right afterwards. To fix, stop ES, wait ~5 s and restart it. To avoid it, end the game with `kill` (TERM), wait for it to exit and only then restart ES. Also avoid `pkill -f <pattern>` when the pattern appears in the SSH command line itself: the command kills its own session. Use `'[W]iiCompiled'` or a script in a file.
- Inside an ES launcher, `systemctl stop emulationstation` kills the launcher itself (same cgroup): use `systemd-run --no-block`.
- Launchers that call `perfmax` leave the CPU at maximum if they are killed: run `sudo perfnorm`.
- Launching over SSH with ES running can cause a pageflip error and a black ES.

## Do not knock yourself out
- `pkill -f <pattern>` and `pgrep -f` match the SSH command line itself and bring the session down. Use `pgrep -x name`, brackets
  (`'[u]a_host'`) or a PID list via `ps -eo pid,args`.
- `pm_gptokeyb_finish` runs `pkill -9 -f gptokeyb`: it kills a session whose command contains "gptokeyb".
- Never overwrite a running `.sh` in place: write to a temporary file and `mv`.

## Seeing the screen
- RK3562: `sudo ffmpeg -f kmsgrab -i - -vf hwdownload,format=bgr0 -frames:v 1 -f rawvideo -pix_fmt rgb24 x.rgb`
  (`format=bgra` in some games; on the RG52 the physical panel is 720x1280, rotate 270°).
- R36S and `wsi=fake` modes: kmsgrab does not work; the port needs its own capture (e.g. `touch /tmp/hdshot.now` in Hades,
  `shot.req` in the pmunity ua_host, `capture.req` in the NextOS adapters).
  (Confirmed again on 2026-12-06 with DroidPlay on the R36S: "Failed to get framebuffer". **Read this section before planning the capture.**)
- A capture does not replace the user: panel cropping, color and smoothness are confirmed by them.

## Buttons
- **Blind injection opens another game through ES.** If ES comes back during the test (a late `systemctl start` from the
  previous test), the injected A presses pick a port in the menu: in Pipistrello (2026-12-13) this opened Bo and killed the
  test through OOM. The injector must ignore presses while `emulationstatio` is active
  (`<ports>/pipistrello/scripts/inject.py`). Time-based navigation also falls apart when the game loads
  more slowly: prefer only "confirm" on the title screen and check by capture where it got to.
- Injection through `/dev/input/eventN` with python-evdev works for navigating, but **do not validate a button map by injection**
  (code 304 is not necessarily the physical bottom button). The user is the one who confirms the map.
- Hold it, re-sending every 8 ms for ~0.35 s (the driver returns the real state).
- **The R36S ("GO-Super Gamepad") has no BTN_START/BTN_SELECT**: START = `BTN_TRIGGER_HAPPY2` (b13), SELECT = `BTN_TRIGGER_HAPPY1`
  (b12) in PortMaster's `gamecontrollerdb.txt`. Injecting `BTN_START` does nothing, and a test script that runs the binary
  without `source control.txt; get_controls` leaves SDL with an internal map without START (UnMetal 2026-12-07: the physical START never became a
  button in the game). Ready-made injector: `<ports>/unmetal/dist/test/inject.py`; run-test with `get_controls` and `AGG_VOL`
  in the same directory.
- "Muted" sound in a test: first check the volume (our run-tests zero the Master when restarting ES) and whether the renderer produces
  non-zero samples, before touching the audio. "Non-zero" is not enough: measure the peak (UnMetal: `host-peak` in
  `src/nextos/native/audren_host.h`). R36S: `Playback` goes from 0 to 237 and 30% still sounds almost muted; a game opened through ES
  inherits the volume the test left behind.

## Measuring
- `tools/handheld/handheld.py collect --pid <game PID>`; read `summary.json` first.
- pmunity logs: `[fps] ... rss N MB` lines in the port's `log.txt`.
- Temperature changes the result (RG52 throttles >75 °C): compare cold with cold, same scene.

## Ending the test without wrecking zram (2026-12-09)

- portgen launchers enlarge zram0 during the session (`lowmem`/`DTR_ZRAM_MB`) and give it back at the end; `swapoff` with ~600 MB in swap
  takes time. Killing the launcher's group (`kill -TERM -$LP` + KILL 4 s later) interrupted that and left the R36S **without swap**
  (Minishoot). Send TERM only to the game's PID (`reports/game.pid`), wait for the launcher to exit and check `/proc/swaps` at the end.
  Ready-made script: `<ports>/minishoot/scripts/r36s-teste.sh`. portgen's `zram-session.sh` now tolerates a repeated `stop`.

## /tmp is RAM: clean up the test folders (2026-12-09)

- On dArkOS `/tmp` is tmpfs (~985 MB on the RG43H). Dumps, captures and smaps from tests left there eat RAM and push the game into swap/OOM. In Absolum, 716 MB of `/tmp/absolum-test.*` caused OOM on every run; once cleaned, the game ran 330 s without OOM.
- At the end of each test: bring back what matters and `rm -rf /tmp/<port>-test.*`. Before measuring RAM: `df -h /tmp` and `free -m` (swap in use with no game running is suspicious).
- `swapoff`/`mkswap` live in `/sbin`: with `sudo -n` use the full path.
