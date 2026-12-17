# Launcher que fecha o EmulationStation durante o jogo e o religa ao sair

- Escopo: dArkOS com systemd (R36S Debian 13, systemd 257); ports PortMaster lançados pelo ES. Testado no Olija em 06/12/2026.
- Por quê: no R36S o ES ocupa ~100–230 MB; jogos no limite de 1 GB ganham essa memória. Testes por SSH costumam parar o
  ES no script de teste, e o launcher real não, então o jogo aberto pelo menu tem menos RAM do que nos testes.
- Armadilha: o `.sh` lançado pelo ES está no cgroup do serviço do ES; `systemctl stop emulationstation` dentro dele mata
  o próprio launcher.
- Solução: o launcher se relança como serviço próprio e esse serviço para o ES. `ExecStopPost=+...` religa o ES quando o
  serviço termina, mesmo se o jogo cair por OOM (o `+` roda como root). Arquivo `keepes` na pasta do port mantém o ES aberto.

```bash
SELF=$(readlink -f "$0")
if [ -z "${PORT_DETACHED:-}" ] && [ ! -f "$(dirname "$SELF")/<pasta>/keepes" ] \
   && systemctl is-active --quiet emulationstation 2>/dev/null \
   && command -v systemd-run >/dev/null && sudo -n true 2>/dev/null; then
  exec sudo -n systemd-run --unit="<nome>-port" --collect --wait --quiet \
    --uid="$(id -un)" --gid="$(id -gn)" -p "ExecStopPost=+/bin/systemctl start emulationstation" \
    -E PORT_DETACHED=1 -E HOME="$HOME" -E TERM="${TERM:-linux}" -E LANG="${LANG:-C.UTF-8}" /bin/bash "$SELF"
fi
if [ "${PORT_DETACHED:-}" = 1 ] && systemctl is-active --quiet emulationstation 2>/dev/null; then
  sudo -n systemctl stop emulationstation
fi
```

- Runtime NextOS NVN (Ninja Gaiden, 16/12): o processo aparece como `terminator2d-ne` (use esse nome no exitwatch/`pgrep`),
  e o launcher precisa de `BC_CAPTURE_FIRST=1`, senão para com `NVN_PRESENT_BLACK` nos quadros pretos do boot. Testar o
  **launcher**, não só o script de teste: variáveis que só o teste exporta escondem essas falhas.
- Teste que reproduz o menu: `sudo sh -c "echo \$\$ > /sys/fs/cgroup/system.slice/emulationstation.service/cgroup.procs;
  exec sudo -u ark -H setsid bash /roms/ports/<Jogo>.sh"`. Pronto: `<ports>/olija/scripts/es-launch-test.sh`.
  Olija: ES inativo e `olija-port` ativo durante o jogo; 5 s após fechar o jogo, ES de volta.
- Launcher completo: `<ports>/olija/port/Olija.sh`. Não testado em ArkOS/firmwares sem systemd-run (ali o bloco não age).
