# Tailscale on dArkOS (RG43H and similar)

Remote SSH access to the console from anywhere, so someone (or an AI agent) can help.
Tested on the RG43H (dArkOS RG43H 1.13, kernel 5.10.226) on 2026-12-09: QR login from a phone and SSH over the tailnet working.

## Install
- Copy `Tailscale.sh` to `/roms/tools/` and the `tailscale/` folder to `/roms/tools/tailscale/`.
- Put `tailscale` and `tailscaled` (package `tailscale_<version>_arm64.tgz` from pkgs.tailscale.com/stable) in `/roms/tools/tailscale/bin/`.
- Everything lives in `/roms` (survives OTA updates). The boot service (`/etc/systemd/system/tailscale-handheld.service`) is created by the menu.

## Use (console + phone only)
Tools → Tailscale → **Turn on / Log in** → a QR code appears → scan it with the phone and log in → "Connected!" with the 100.x IP.
Enable **Start on boot** to reconnect automatically.

## Giving access to whoever is helping
- If the helper is on the **same account**: the 100.x IP is enough.
- **Different** account: in the Tailscale admin panel, Share the device with the helper's account.
- No account: send the **link** below the QR code to the helper so they open it in their own account (the console joins their tailnet).

## For AI agents (no interactive terminal)
- First connection: `ssh -o StrictHostKeyChecking=accept-new ark@100.x.y.z` (otherwise "Host key verification failed").
- The agent does not type a password: put its **public key** in `/home/ark/.ssh/authorized_keys`.
- Change the default `ark` password before exposing SSH.

## Technical details
- The RG43H kernel has no `CONFIG_TUN` (not even as a module) → `tailscaled --tun=userspace-networking`. Connections arriving over the
  tailnet show up in sshd coming from `127.0.0.1`; the console reaches other nodes only through a SOCKS5/HTTP proxy (not needed for support).
- The console font (Lat7-Terminus) lacks the half blocks used by `tailscale up --qr`: `qr.py` redraws the QR with
  white/black background spaces (2 columns per module) using the 12x6 font.
- The menu is in English because the console font has no accented characters.
