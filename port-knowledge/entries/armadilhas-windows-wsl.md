# Armadilhas do PC (Windows + Git Bash + WSL)

- PowerShell 5.1 `Get-Content`/`Set-Content` estraga acentos (lê UTF-8 como ANSI, grava BOM). Use as ferramentas de edição ou Python.
- Python no Windows: `Path.write_text`/`open(..., "w")` grava `\n` como `\r\n`. Um `.sh` reescrito assim quebra no console
  (`$'\r': command not found`); no Gunbrella o `run-test.sh` parou depois de desligar o ES. Use `write_bytes`/`newline="\n"`
  e confira com `grep -c $'\r'` antes de enviar.
- `Compress-Archive` do PS 5.1 grava `\` nos caminhos do zip: use 7z ou Python `zipfile`.
- `wsl bash -c "..."` perde `$VAR` e aspas: grave um `.sh` (LF) e rode `MSYS_NO_PATHCONV=1 wsl -d Ubuntu-26.04 -- bash /mnt/.../x.sh`.
  Passar `$HOME` do PowerShell criou uma pasta "OME".
- No Git Bash, caminhos que começam com `/` viram caminhos do Windows: `MSYS_NO_PATHCONV=1`.
  Sintoma enganoso (Minishoot, 09/12/2026): um auxiliar paramiko `put local /roms/...` dava `OSError: Socket is closed`
  (o `cat >` remoto morria com `C:/Program Files/Git/roms/...`) e o SFTP `No such file`. Com a variável, passe o caminho
  local como `C:/...`. Auxiliar pronto: `<ports>/minishoot/scripts/r36s.py`.
- WSL tem 8 CPUs (o PC todo) e 14 GB pelo `.wslconfig` (era 4 até dez/2026). Builds longos com `nice` se houver outro build.
  Build em container arm64 (`--platform linux/arm64`) roda emulado por qemu: o `configure` é sequencial e lento; só o `make` usa todos os núcleos.
- Compilar para o console: o gcc cruzado do Ubuntu puxa glibc nova (2.43). Use clang + `--sysroot` de um Debian
  (trixie arm64 para dArkOS; buster armhf para GLIBC_2.4) ou `zig cc` com alvo `arm-linux-gnueabihf.2.28`.
  Para ArkOS genérico: glibc ≤ 2.30.
- Python no Windows existe (`python`), mas para ferramentas Linux (UnityPy, pmu, dotnet/ilspycmd) use o venv do WSL `~/gk/venv`.
- Docker do WSL roda arm64 por qemu (lento: pmu oficial levou 1h20).
- Para testar um ELF ARM64 no QEMU user-mode, o sysroot de compilação pode ter a SDL2 mas faltar uma dependência transitiva (no Witcher 2, `libpulse.so.0`). Use um runtime ARM64 separado da mesma distribuição, com loader e bibliotecas do mesmo conjunto. Exemplo funcional em `<ports>/witcher2/scripts/fetch-linux-runtime.sh` e `boot-linux-arm64.sh`. Passe o caminho do log explicitamente ao invocar o loader, pois o jogo pode resolver a pasta do executável como a do loader. O RSS medido dessa forma é do processo QEMU. Meça o jogo nativo no console para avaliar a RAM disponível.

## `git push` no WSL fica parado sem erro
Clone do WSL sem `credential.helper` (ex.: `~/Arch-R`) espera usuário/senha num terminal que não existe: o push fica
parado para sempre (visto 14/12/2026, 12 min). Use o token do `gh` do Windows, sem imprimir:
`$env:GHTOK=(gh auth token); $env:WSLENV="GHTOK"` e, no `.sh`, `GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c 'credential.helper=!f() { echo username=x-access-token; echo "password=$GHTOK"; }; f' push ...`.
Depois `Remove-Item Env:GHTOK`.
