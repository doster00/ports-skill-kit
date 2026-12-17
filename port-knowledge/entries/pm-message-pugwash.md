# The PortMaster window flickers and fights the game for the screen

- Scope: dArkOS, PortMaster 2026.06, RG52, Nov 2026 (Level Devil).
- Cause: `pm_message` opens `pugwash ... fifo_control`; `PortMasterDialogExit` kills `$PM_PID`, which is the intermediate `sudo`: the python process stays alive.
- Fix: in launchers, do not call `pm_message` before opening the game; use `echo` for the log and keep `pm_message` only on error paths.
- If cleanup is needed: kill pugwash by PID; first delete `/dev/shm/portmaster/pm_input` and `pm_done`, otherwise `pm_finish` hangs and ES does not come back.
