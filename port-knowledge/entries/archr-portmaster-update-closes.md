# Arch-R: PortMaster downloads an update and closes (every time)

Scope: Arch-R (any device), PortMaster ≥ 2026.11, after running a port. Verified 2026-12-14 on the RG43H (Arch-R 3.2.0).

## Symptom
First launch is fine. After playing a port, PortMaster opens, "downloads an update" and closes; this repeats on every launch.
`version` in `/storage/roms/ports/PortMaster` does not change; `/storage/roms/tools/PortMaster` (a new copy) appears with `.pugwash-reboot`.

## Cause
- `runemu.sh` (`tools_view`) creates `/run/archr/tools` (the target of `/opt/system/Tools`) for ports whose script mentions
  `/opt/system/Tools` (the standard header does) and does not remove it at the end.
- `harbourmaster/config.py` (`detect_paths`) sees `/opt/system/Tools` as a folder → ArkOS branch → tools_dir `/roms/tools`.
- Self-update installs into `/roms/tools/PortMaster` and leaves `.pugwash-reboot` there; `utils/pm_launch.txt` looks for the notice
  in `$controlfolder` (`/roms/ports/PortMaster`) and exits.

## Fix (without touching the system)
`/storage/.config/profile.d/060-portmaster-tools`: `export HM_TOOLS_DIR=/storage/roms/ports`
(`start_portmaster.sh` reads `/etc/profile`; `config.py` honors `HM_TOOLS_DIR`). Then delete `/run/archr/tools` and the copy
`/storage/roms/tools/PortMaster`. Rollback: delete the file.

Diagnosis: PortMaster's `log.txt` shows `HM_DEFAULT_TOOLS_DIR: /roms/tools` when the problem is present.

Upstream: PR https://github.com/archr-linux/Arch-R/pull/107 (export in `portmaster_prepare`), opened 2026-12-14.
