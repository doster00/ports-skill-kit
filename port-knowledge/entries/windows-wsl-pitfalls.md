# PC pitfalls (Windows + Git Bash + WSL)

- PowerShell 5.1 `Get-Content`/`Set-Content` ruins accents (reads UTF-8 as ANSI, writes a BOM). Use the editing tools or Python.
- Python on Windows: `Path.write_text`/`open(..., "w")` writes `\n` as `\r\n`. A `.sh` rewritten this way breaks on the console
  (`$'\r': command not found`); in Gunbrella the `run-test.sh` stopped after turning ES off. Use `write_bytes`/`newline="\n"`
  and check with `grep -c $'\r'` before sending.
- PS 5.1's `Compress-Archive` writes `\` in zip paths: use 7z or Python `zipfile`.
- `wsl bash -c "..."` loses `$VAR` and quotes: write a `.sh` (LF) and run `MSYS_NO_PATHCONV=1 wsl -d Ubuntu-26.04 -- bash /mnt/.../x.sh`.
  Passing PowerShell's `$HOME` created a folder named "OME".
- In Git Bash, paths starting with `/` become Windows paths: `MSYS_NO_PATHCONV=1`.
  Misleading symptom (Minishoot, 2026-12-09): a paramiko helper `put local /roms/...` gave `OSError: Socket is closed`
  (the remote `cat >` died with `C:/Program Files/Git/roms/...`) and SFTP `No such file`. With the variable set, pass the local
  path as `C:/...`. Ready helper: `<ports>/minishoot/scripts/r36s.py`.
- WSL has 8 CPUs (the whole PC) and 14 GB via `.wslconfig` (it was 4 until Dec 2026). Long builds with `nice` if another build is running.
  A build in an arm64 container (`--platform linux/arm64`) runs emulated by qemu: `configure` is sequential and slow; only `make` uses all cores.
- Compiling for the console: Ubuntu's cross gcc pulls in a new glibc (2.43). Use clang + `--sysroot` from a Debian
  (trixie arm64 for dArkOS; buster armhf for GLIBC_2.4) or `zig cc` with target `arm-linux-gnueabihf.2.28`.
  For generic ArkOS: glibc ≤ 2.30.
- Python exists on Windows (`python`), but for Linux tools (UnityPy, pmu, dotnet/ilspycmd) use the WSL venv `~/gk/venv`.
- WSL's Docker runs arm64 through qemu (slow: the official pmu took 1h20).
- To test an ARM64 ELF in QEMU user-mode, the build sysroot may have SDL2 but lack a transitive dependency (in Witcher 2, `libpulse.so.0`). Use a separate ARM64 runtime of the same distribution, with the loader and libraries of the same set. Working example in `<ports>/witcher2/scripts/fetch-linux-runtime.sh` and `boot-linux-arm64.sh`. Pass the log path explicitly when invoking the loader, since the game may resolve the executable folder as the loader's. RSS measured this way is the QEMU process's. Measure the native game on the console to evaluate available RAM.

## `git push` on WSL hangs with no error
A WSL clone without `credential.helper` (e.g. `~/Arch-R`) waits for a username/password on a terminal that does not exist: the push hangs
forever (seen 2026-12-14, 12 min). Use the Windows `gh` token, without printing it:
`$env:GHTOK=(gh auth token); $env:WSLENV="GHTOK"` and, in the `.sh`, `GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c 'credential.helper=!f() { echo username=x-access-token; echo "password=$GHTOK"; }; f' push ...`.
Afterwards `Remove-Item Env:GHTOK`.
