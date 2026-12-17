#!/bin/bash
set -eu
PORT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/@@SLUG@@" && pwd -P) || exit 1
unset LD_PRELOAD LD_LIBRARY_PATH
from_ports=0
# EmulationStation closes during the game (frees memory) and comes back when the game exits.
# To keep it open, create an empty file called keepes in the port folder.
if [ -f "$PORT_DIR/keepes" ] && grep -q emulationstation /proc/$$/cgroup 2>/dev/null;then from_ports=1;fi
mkdir -p "$PORT_DIR/reports"
# a zip extracted on a PC may lose the execute bit (ext4 card)
chmod +x "$PORT_DIR"/*.sh "$PORT_DIR/runtime/ld-linux-aarch64.so.1" 2>/dev/null || true
exec >>"$PORT_DIR/reports/menu-dispatch.log" 2>&1
printf '\n%s frontend_launch=%s root=%s\n' "$(date -u +%Y%m%d-%H%M%S)" "$from_ports" "$PORT_DIR"
if command -v systemd-run >/dev/null && sudo -n true 2>/dev/null;then
 exec sudo -n systemd-run --unit="@@SLUG@@-port-$(id -u)" --collect --wait \
  --uid="$(id -un)" --gid="$(id -gn)" --working-directory="$PORT_DIR" \
  /usr/bin/setsid --fork --wait /bin/bash "$PORT_DIR/run-console.sh" "$from_ports"
fi
exec setsid --fork --wait /bin/bash "$PORT_DIR/run-console.sh" "$from_ports"
