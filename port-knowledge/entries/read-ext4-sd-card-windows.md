# Reading the journal/configs of an ext4 card (Arch-R, ROCKNIX) on Windows without Wi-Fi

Scope: systems with `/storage` on ext4 (Arch-R, ROCKNIX, JELOS) when the console has no network.
Verified on 2026-12-14 (Arch-R 3.2.0 on the RG43H, USB card reader).

## What does not work
- `wsl --mount \\.\PHYSICALDRIVEn --partition 3` with a USB card reader: `ERROR_INVALID_DRIVE`
  (without administrator it gives `WSL_E_ELEVATION_NEEDED_TO_MOUNT_DISK`). WSL does not attach a USB reader.

## What works (read-only on the card)
1. `Get-Partition -DiskNumber N` (no administrator) → offset/size of the STORAGE partition.
2. In an **administrator** PowerShell, copy the raw range to a file:
   ready script `Claude-contexto/projetos/ArchR-RK3562/rg43h-dtb/copiar-storage.ps1`
   (checks the disk size first; adjust disk number, size and partition).
3. In WSL, on the **copy**: `e2fsck -fy storage.img` (applies the pending journal, on the copy only) and
   `debugfs -R "rdump /.cache/log /tmp/out" storage.img` (also `/.config`, `/.cache/error-reports`).
4. `journalctl --file .../system.journal -o short-monotonic --no-pager`.

## Pitfalls
- Arch-R's journald is persistent, but only writes to the card every 5 min: if the console was
  powered off by force, the last minutes (the user's tests) are lost. Before a forced power-off,
  wait 5+ min after reproducing the problem.
- WSL does not automatically mount removable drives (`/mnt/e` does not exist): copy through Git Bash.
- Delete the image (GBs) when done; keep only the logs.
