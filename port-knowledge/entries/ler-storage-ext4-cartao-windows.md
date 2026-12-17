# Ler o journal/configs de um cartão ext4 (Arch-R, ROCKNIX) no Windows sem Wi-Fi

Escopo: sistemas com `/storage` em ext4 (Arch-R, ROCKNIX, JELOS) quando o console está sem rede.
Verificado em 14/12/2026 (Arch-R 3.2.0 no RG43H, leitor de cartão USB).

## O que não funciona
- `wsl --mount \\.\PHYSICALDRIVEn --partition 3` com leitor de cartão USB: `ERROR_INVALID_DRIVE`
  (sem administrador dá `WSL_E_ELEVATION_NEEDED_TO_MOUNT_DISK`). O WSL não anexa leitor USB.

## O que funciona (só leitura do cartão)
1. `Get-Partition -DiskNumber N` (sem administrador) → offset/tamanho da partição STORAGE.
2. Em PowerShell **administrador**, copiar a faixa crua para um arquivo:
   script pronto `Claude-contexto/projetos/ArchR-RK3562/rg43h-dtb/copiar-storage.ps1`
   (confere o tamanho do disco antes; ajuste número do disco, tamanho e partição).
3. No WSL, sobre a **cópia**: `e2fsck -fy storage.img` (aplica o diário pendente, só na cópia) e
   `debugfs -R "rdump /.cache/log /tmp/out" storage.img` (também `/.config`, `/.cache/error-reports`).
4. `journalctl --file .../system.journal -o short-monotonic --no-pager`.

## Armadilhas
- O journald do Arch-R é persistente, mas só grava no cartão de 5 em 5 min: se o console foi
  desligado à força, os últimos minutos (os testes do usuário) se perdem. Antes de desligar à força,
  espere 5+ min depois de reproduzir o problema.
- O WSL não monta automaticamente unidades removíveis (`/mnt/e` não existe): copie pelo Git Bash.
- Apague a imagem (GBs) ao terminar; guarde só os logs.
