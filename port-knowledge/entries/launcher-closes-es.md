# Launcher that closes EmulationStation during the game and restarts it on exit

- Scope: dArkOS with systemd (R36S Debian 13, systemd 257); PortMaster ports launched by ES. Tested on Olija on 2026-12-06.
- Why: on the R36S ES takes ~100–230 MB; games at the 1 GB limit gain that memory. SSH tests usually stop
  ES in the test script and the real launcher does not, so a game opened from the menu has less RAM than in the tests.
- Pitfall: the `.sh` launched by ES lives in ES's service cgroup; `systemctl stop emulationstation` inside it kills
  the launcher itself.
- Solution: the launcher relaunches itself as its own service and that service stops ES. `ExecStopPost=+...` restarts ES when the
  service ends, even if the game dies from OOM (the `+` runs as root). A `keepes` file in the port folder keeps ES open.

```bash
SELF=$(readlink -f "$0")
if [ -z "${PORT_DETACHED:-}" ] && [ ! -f "$(dirname "$SELF")/<folder>/keepes" ] \
   && systemctl is-active --quiet emulationstation 2>/dev/null \
   && command -v systemd-run >/dev/null && sudo -n true 2>/dev/null; then
  exec sudo -n systemd-run --unit="<name>-port" --collect --wait --quiet \
    --uid="$(id -un)" --gid="$(id -gn)" -p "ExecStopPost=+/bin/systemctl start emulationstation" \
    -E PORT_DETACHED=1 -E HOME="$HOME" -E TERM="${TERM:-linux}" -E LANG="${LANG:-C.UTF-8}" /bin/bash "$SELF"
fi
if [ "${PORT_DETACHED:-}" = 1 ] && systemctl is-active --quiet emulationstation 2>/dev/null; then
  sudo -n systemctl stop emulationstation
fi
```

- NextOS NVN runtime (Ninja Gaiden, 2026-12-16): the process shows up as `terminator2d-ne` (use that name in exitwatch/`pgrep`),
  and the launcher needs `BC_CAPTURE_FIRST=1`, otherwise it stops with `NVN_PRESENT_BLACK` on the black boot frames. Test the
  **launcher**, not just the test script: variables that only the test exports hide these failures.
- A test that reproduces the menu: `sudo sh -c "echo \$\$ > /sys/fs/cgroup/system.slice/emulationstation.service/cgroup.procs;
  exec sudo -u ark -H setsid bash /roms/ports/<Game>.sh"`. Ready-made: `<ports>/olija/scripts/es-launch-test.sh`.
  Olija: ES inactive and `olija-port` active during the game; 5 s after closing the game, ES is back.
- Full launcher: `<ports>/olija/port/Olija.sh`. Not tested on ArkOS/firmwares without systemd-run (there the block does nothing).
