#!/bin/bash
# Tailscale for dArkOS - menu in Tools. Login by QR code with the phone.
# Files: /roms/tools/tailscale (binaries, state, helpers). Porter: doster00.

. /roms/tools/tailscale/ts.sh
UNIT=/etc/systemd/system/tailscale-handheld.service

sudo chmod 666 /dev/tty1 /dev/uinput
export TERM=linux
printf "\033c\e[?25l" > /dev/tty1
CF=/usr/share/consolefonts
SCRW=$(cut -d, -f1 /sys/class/graphics/fb0/virtual_size 2>/dev/null)
if [ "${SCRW:-0}" -ge 800 ]; then   # RG43H and larger screens
  FONT=$CF/Lat7-TerminusBold22x11.psf.gz; QRFONT=$CF/Lat7-Terminus12x6.psf.gz; QRW=2
  EXITFONT=$CF/Lat7-Terminus20x10.psf.gz; height=20; width=60
else                                 # 640x480 (R36S and similar)
  FONT=$CF/Lat7-Terminus16.psf.gz; QRFONT=$CF/Lat7-VGA8.psf.gz; QRW=1
  EXITFONT=$CF/Lat7-Terminus16.psf.gz; height=15; width=55
fi
sudo setfont $FONT

export SDL_GAMECONTROLLERCONFIG_FILE="/opt/inttools/gamecontrollerdb.txt"
pgrep -f gptokeyb >/dev/null && pgrep -f gptokeyb | sudo xargs kill -9
/opt/inttools/gptokeyb -1 "Tailscale.sh" -c "/opt/inttools/keys.gptk" >/dev/null 2>&1 &

ExitMenu() {
  printf "\033c" > /dev/tty1
  pgrep -f gptokeyb >/dev/null && pgrep -f gptokeyb | sudo xargs kill -9
  sudo setfont $EXITFONT
  sudo systemctl restart ogage &
  exit 0
}
trap ExitMenu EXIT

msg() { dialog --clear --msgbox "$1" $height $width > /dev/tty1; }

# First run: download the Tailscale binaries (official static build).
InstallBin() {
  [ -x "$TSDIR/bin/tailscaled" ] && return 0
  case $(uname -m) in aarch64) A=arm64 ;; armv7l|armv6l) A=arm ;; *) msg "\nUnsupported CPU: $(uname -m)"; exit 1 ;; esac
  dialog --infobox "\nFirst run: downloading Tailscale ($A)...\nThis needs Wi-Fi and takes a minute." 7 $width > /dev/tty1
  V=$(curl -fsSL "https://pkgs.tailscale.com/stable/?mode=json" | grep -o "tailscale_[0-9.]*_${A}.tgz" | head -1)
  T=$(mktemp -d)
  if [ -n "$V" ] && curl -fsSL -o $T/ts.tgz "https://pkgs.tailscale.com/stable/$V" && tar xzf $T/ts.tgz -C $T; then
    mkdir -p "$TSDIR/bin" "$TSDIR/state"
    cp $T/tailscale_*/tailscale $T/tailscale_*/tailscaled "$TSDIR/bin/"
    rm -rf $T
    msg "\nTailscale $($TSDIR/bin/tailscale version | head -1) installed."
  else
    rm -rf $T
    msg "\nDownload failed. Connect to Wi-Fi and try again."
    exit 1
  fi
}
InstallBin

Login() {
  dialog --infobox "\nStarting Tailscale..." 5 $width > /dev/tty1
  ts_start
  [ "$(ts_state)" = "Running" ] && { msg "\nAlready connected.\n\nTailscale IP: $(ts_ip)"; return; }
  rm -f /tmp/ts-up.txt
  sudo $TS up --qr --hostname="$(hostname)" --timeout=600s > /tmp/ts-up.txt 2>&1 &
  for i in $(seq 40); do grep -q "login.tailscale.com" /tmp/ts-up.txt && break; sleep 0.5; done
  url=$(grep -o "https://login.tailscale.com/[^ ]*" /tmp/ts-up.txt | head -1)
  [ -z "$url" ] && { msg "\nCould not get a login link.\nIs Wi-Fi connected?\n\n$(tail -3 /tmp/ts-up.txt)"; return; }
  sleep 1
  sudo setfont $QRFONT
  printf "\033c" > /dev/tty1
  { echo "  Scan with your phone and log in to Tailscale:"; echo;
    python3 /roms/tools/tailscale/qr.py /tmp/ts-up.txt $QRW | sed 's/^/  /'; echo;
    echo "  $url"; echo; echo "  Waiting for login... (Select+Start cancels)"; } > /dev/tty1
  for i in $(seq 300); do [ "$(ts_state)" = "Running" ] && break; sleep 2; done
  sudo setfont $FONT
  if [ "$(ts_state)" = "Running" ]; then
    msg "\nConnected!\n\nName: $(hostname)\nTailscale IP: $(ts_ip)\n\nSSH: ssh ark@$(ts_ip)"
  else
    msg "\nLogin not finished. Try again."
  fi
}

Status() {
  st=$(ts_state); ssh=$(systemctl is-active ssh 2>/dev/null)
  boot=$([ -e $UNIT ] && systemctl is-enabled tailscale-handheld 2>/dev/null || echo disabled)
  ip=""; [ "$st" = "Running" ] && ip="\nTailscale IP: $(ts_ip)\nSSH from the tailnet: ssh ark@$(ts_ip)"
  msg "\nTailscale: $st$ip\n\nSSH service: $ssh\nStart on boot: $boot\n\nTip: change the default password\n(Options > Change Password)."
}

Autostart() {
  if [ -e $UNIT ] && systemctl is-enabled tailscale-handheld >/dev/null 2>&1; then
    sudo systemctl disable tailscale-handheld >/dev/null 2>&1
    msg "\nStart on boot: OFF"
  else
    sudo tee $UNIT >/dev/null <<EOF
[Unit]
Description=Tailscale (handheld, userspace)
After=network-online.target local-fs.target
RequiresMountsFor=/roms

[Service]
ExecStart=/bin/bash /roms/tools/tailscale/ts.sh daemon
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable tailscale-handheld >/dev/null 2>&1
    msg "\nStart on boot: ON"
  fi
}

MainMenu() {
  while true; do
    st=$(ts_state)
    if [ "$st" = "Off" ]; then t1="Turn on / Log in"; else t1="Log in (QR code)"; fi
    choice=$(dialog --clear --backtitle "Tailscale    status: $st" --title "Tailscale" \
      --cancel-label "Exit" --menu "Choose:" $height $width 8 \
      1 "$t1" 2 "Status / IP" 3 "Turn off" 4 "Start on boot (on/off)" \
      5 "Enable SSH" 6 "Log out (remove this device)" 7 "Exit" 2>&1 > /dev/tty1) || ExitMenu
    case $choice in
      1) Login ;;
      2) Status ;;
      3) ts_stop; msg "\nTailscale is off." ;;
      4) Autostart ;;
      5) sudo systemctl enable --now ssh >/dev/null 2>&1; msg "\nSSH: $(systemctl is-active ssh)" ;;
      6) ts_start; sudo $TS logout >/dev/null 2>&1; msg "\nLogged out. Scan a new QR to log in again." ;;
      7) ExitMenu ;;
    esac
  done
}

MainMenu
