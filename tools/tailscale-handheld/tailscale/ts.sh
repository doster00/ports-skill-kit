#!/bin/bash
# Funcoes comuns do Tailscale para dArkOS (sem TUN no kernel -> userspace).
TSDIR=/roms/tools/tailscale
SOCK=/run/tailscaled.sock
TS="$TSDIR/bin/tailscale --socket=$SOCK"

ts_running() { pgrep -f "$TSDIR/bin/tailscaled" >/dev/null; }

ts_start() {
  ts_running && return 0
  mkdir -p "$TSDIR/state"
  sudo nohup "$TSDIR/bin/tailscaled" --tun=userspace-networking \
    --statedir="$TSDIR/state" --socket=$SOCK >/tmp/tailscaled.log 2>&1 &
  for i in $(seq 20); do sudo $TS status >/dev/null 2>&1 && return 0; \
    sudo $TS status 2>&1 | grep -qiE "logged out|needslogin|stopped" && return 0; sleep 0.5; done
}

ts_stop() { sudo $TS down >/dev/null 2>&1; sudo pkill -f "$TSDIR/bin/tailscaled"; }

ts_state() {  # Running / NeedsLogin / Stopped / Off
  ts_running || { echo Off; return; }
  sudo $TS status --json 2>/dev/null | grep -m1 '"BackendState"' | sed 's/.*: *"\(.*\)".*/\1/'
}

ts_ip() { sudo $TS ip -4 2>/dev/null | head -1; }

case "$1" in
  daemon)  # usado pelo servico de boot
    exec "$TSDIR/bin/tailscaled" --tun=userspace-networking --statedir="$TSDIR/state" --socket=$SOCK ;;
esac
