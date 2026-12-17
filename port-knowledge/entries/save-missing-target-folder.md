# Save fails: target folder does not exist (iOS/Android app loader)

**Scope:** loaders that run iOS/Android binaries (the Hades hdloader; applies to so_loader/apkport in general).
**Seen in:** Hades, 2026-12-09, user log on an R36S with a fresh install.

## Symptom
Nothing saves. The game writes a temporary file (`<file>_<UUID>`) and the `rename`/move into the profile folder fails with
`No such file or directory`; the game reports `Failed to save`. It looks like a permission problem, but it is not: the temporary `fopen(wb)` works.

## Cause
The game only creates the profile folder on its first-run path. When the preferences (NSUserDefaults/SharedPreferences) say
the profile already exists but the saves folder is gone (deleted, partial copy), it goes straight to the destination and the move fails.
In Hades: a clean fresh install worked; keeping `defaults` and deleting `Documents` reproduced the error (2026-12-09).

## Fix
1. Launcher: `mkdir -p` the saves folder before starting (immediate effect, no rebuild).
2. Loader: in the `rename` hook, if it fails and the destination folder does not exist, create the folders and retry
   (`<ports>/hades-port/src/libc_extra.cpp`, `p_rename`).

## To avoid repeating this
Test with an empty data folder **and** with only the saves deleted (preferences kept); use a separate data folder
(in Hades: `files=files-test` in a test hd.cfg) so the user's saves are not touched.
Telling them apart: `Permission denied`/`EACCES` = permission; `ENOENT` on the destination = missing folder; `EXDEV` = move across filesystems.
