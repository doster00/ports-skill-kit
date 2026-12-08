# Armadilhas do PC (Windows + Git Bash + WSL)

- PowerShell 5.1 `Get-Content`/`Set-Content` estraga acentos (lê UTF-8 como ANSI, grava BOM). Use as ferramentas de edição ou Python.
- Python no Windows: `Path.write_text`/`open(..., "w")` grava `\n` como `\r\n`. Um `.sh` reescrito assim quebra no console
  (`$'\r': command not found`); no Gunbrella o `run-test.sh` parou depois de desligar o ES. Use `write_bytes`/`newline="\n"`
  e confira com `grep -c $'\r'` antes de enviar.
- `Compress-Archive` do PS 5.1 grava `\` nos caminhos do zip: use 7z ou Python `zipfile`.
- `wsl bash -c "..."` perde `$VAR` e aspas: grave um `.sh` (LF) e rode `MSYS_NO_PATHCONV=1 wsl -d Ubuntu-26.04 -- bash /mnt/.../x.sh`.
  Passar `$HOME` do PowerShell criou uma pasta "OME".
- No Git Bash, caminhos que começam com `/` viram caminhos do Windows: `MSYS_NO_PATHCONV=1`.
- WSL tem 4 CPUs por escolha (calor): não aumente; builds longos com `nice`/`-j3` se houver outro build.
- Compilar para o console: o gcc cruzado do Ubuntu puxa glibc nova (2.43). Use clang + `--sysroot` de um Debian
  (trixie arm64 para dArkOS; buster armhf para GLIBC_2.4) ou `zig cc` com alvo `arm-linux-gnueabihf.2.28`.
  Para ArkOS genérico: glibc ≤ 2.30.
- Python no Windows existe (`python`), mas para ferramentas Linux (UnityPy, pmu, dotnet/ilspycmd) use o venv do WSL `~/gk/venv`.
- Docker do WSL roda arm64 por qemu (lento: pmu oficial levou 1h20).
