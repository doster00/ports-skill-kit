# ROM partition on exFAT: what breaks

- Scope: all consoles with dArkOS/ArkOS (`/roms`, `EASYROMS` on Windows).
- No symlinks or `+x` bit: the launcher does `chmod`; the port's links go to `/tmp`; Wine/box on ext4 (loop or rootfs).
- `rm -rf` can fail with "Directory not empty" (BioShock setup): make the removal tolerant and retry.
- A power loss during a large write left `/roms` "not properly unmounted" and the kernel remounted read-only.
  Repair: stop ES (and forceclose), `umount /opt/system/Tools` (bind of `/roms/tools`), `umount /roms`, `fsck.exfat -y`, mount again.
- Powering off with the button dirties the partition: Windows asks for a check; `chkdsk /f` only clears the bit.
- Swap on a loop file on exFAT hung the R36S.
- Writing large files: `dd oflag=dsync` (Diablo II prefix) and a charged battery.
