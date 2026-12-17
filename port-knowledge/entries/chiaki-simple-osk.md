# Chiaki Simples: reading the dArkOS keyboard

On the RG43H, Chiaki Simples reported 63 characters for an eight-digit PIN (2026-12-10). The `/usr/bin/osk` wrapper captures the last
stderr line, which can be a Python message instead of the typed value. The menu also ignored the keyboard's status.

In `/roms/tools/chiaki-simples/chiaki-tui.sh`, `read_osk` uses the return value of `OSK.main()` from `/opt/inttools/osk.py`. The confirmed
text goes out on descriptor 3, the interface goes to tty1 and errors go to `logs/osk.log`. The fields abandon the attempt if the keyboard
fails or is cancelled. Validated: Bash syntax, creation of the OSK object on the device, and confirmation/cancellation with a simulated
return. Physical typing and pairing pending.

Original on the RG43H: `chiaki-tui.sh.before-osk-output` (SHA-256 `d8bf356d37f501c0288b60bde2ebdbc5c24e9994f79d93ee4c12f61fd45cd566`).
To revert, close Chiaki Simples and copy the backup over the script.
