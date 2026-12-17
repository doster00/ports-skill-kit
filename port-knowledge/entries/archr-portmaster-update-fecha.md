# Arch-R: PortMaster baixa atualização e fecha (sempre de novo)

Escopo: Arch-R (qualquer aparelho), PortMaster ≥ 2026.11, depois de rodar um port. Verificado em 14/12/2026 no RG43H (Arch-R 3.2.0).

## Sintoma
Primeira abertura ok. Depois de jogar um port, o PortMaster abre, "baixa um update" e fecha; a cada abertura repete.
`version` em `/storage/roms/ports/PortMaster` não muda; aparece `/storage/roms/tools/PortMaster` (cópia nova) com `.pugwash-reboot`.

## Causa
- `runemu.sh` (`tools_view`) cria `/run/archr/tools` — alvo de `/opt/system/Tools` — para ports cujo script cita
  `/opt/system/Tools` (o cabeçalho padrão cita) e não apaga ao fim.
- `harbourmaster/config.py` (`detect_paths`) vê `/opt/system/Tools` como pasta → ramo ArkOS → tools_dir `/roms/tools`.
- A autoatualização instala em `/roms/tools/PortMaster` e deixa `.pugwash-reboot` lá; `utils/pm_launch.txt` procura o aviso
  em `$controlfolder` (`/roms/ports/PortMaster`) e encerra.

## Correção (sem mexer no sistema)
`/storage/.config/profile.d/060-portmaster-tools`: `export HM_TOOLS_DIR=/storage/roms/ports`
(`start_portmaster.sh` lê `/etc/profile`; `config.py` respeita `HM_TOOLS_DIR`). Depois apagar `/run/archr/tools` e a cópia
`/storage/roms/tools/PortMaster`. Reversão: apagar o arquivo.

Diagnóstico: `log.txt` do PortMaster mostra `HM_DEFAULT_TOOLS_DIR: /roms/tools` quando o problema está presente.

Upstream: PR https://github.com/archr-linux/Arch-R/pull/107 (export no `portmaster_prepare`), aberto 14/12/2026.
