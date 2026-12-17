TAILSCALE FOR dArkOS (R36S, RG43H and similar) - by doster00
============================================================

Lets someone help you on the console remotely, over SSH, from anywhere.

INSTALL
1. Take the card out of the console and put it in the PC.
2. Open the ROMs partition (EASYROMS) and go into the "tools" folder.
3. Copy the file "Tailscale.sh" and the folder "tailscale" into it.
4. Put the card back in the console and power it on.
   If "Tailscale" does not show up under Tools, restart the console.

USE
1. Turn on the console's Wi-Fi.
2. Open Tools > Tailscale. The first time, it downloads Tailscale (about 1 minute).
3. Choose "Turn on / Log in". A QR code appears.
4. Scan it with your phone and log in to Tailscale (create a free account if you do not have one).
5. "Connected!" will appear with an IP that starts with 100.
6. Enable "Start on boot" to reconnect automatically when the console starts.

GIVING ACCESS TO WHOEVER IS HELPING
- No account: instead of scanning the QR, send the LINK below the QR to
  the helper. They open it in their own account and the console joins their network.
- With your own account: on the Tailscale website, use "Share" on the device and send the
  invitation to the helper.
- Done? Use "Log out" in the menu, or switch it off with "Turn off".

SECURITY
- Change the default password (ark) in Options > Change Password before allowing access.
- Turn Tailscale off ("Turn off") in very heavy games: it uses about 35 MB of RAM.

REMOVE
- Disable "Start on boot", delete "Tailscale.sh" and the "tailscale" folder from tools.
