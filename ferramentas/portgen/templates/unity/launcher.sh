#!/bin/bash
set -eu
PORT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/@@SLUG@@" && pwd -P) || exit 1
unset LD_PRELOAD LD_LIBRARY_PATH
from_ports=0
# O EmulationStation fecha durante o jogo (libera memoria) e volta ao sair do jogo.
# Para mante-lo aberto, crie um arquivo vazio chamado keepes na pasta do port.
if [ -f "$PORT_DIR/keepes" ] && grep -q emulationstation /proc/$$/cgroup 2>/dev/null;then from_ports=1;fi
mkdir -p "$PORT_DIR/reports"
# zip extraido no PC pode perder o bit de execucao (cartao ext4)
chmod +x "$PORT_DIR"/*.sh "$PORT_DIR/runtime/ld-linux-aarch64.so.1" 2>/dev/null || true
exec >>"$PORT_DIR/reports/menu-dispatch.log" 2>&1
printf '\n%s frontend_launch=%s root=%s\n' "$(date -u +%Y%m%d-%H%M%S)" "$from_ports" "$PORT_DIR"
if command -v systemd-run >/dev/null && sudo -n true 2>/dev/null;then
 exec sudo -n systemd-run --unit="@@SLUG@@-port-$(id -u)" --collect --wait \
  --uid="$(id -un)" --gid="$(id -gn)" --working-directory="$PORT_DIR" \
  /usr/bin/setsid --fork --wait /bin/bash "$PORT_DIR/run-console.sh" "$from_ports"
fi
exec setsid --fork --wait /bin/bash "$PORT_DIR/run-console.sh" "$from_ports"
