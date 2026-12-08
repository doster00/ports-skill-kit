# Janela do PortMaster pisca e disputa a tela com o jogo

- Escopo: dArkOS, PortMaster 2026.06, RG52, nov/2026 (Level Devil).
- Causa: `pm_message` abre o `pugwash ... fifo_control`; `PortMasterDialogExit` mata `$PM_PID`, que é o `sudo` intermediário: o python continua vivo.
- Correção: em launchers, não chame `pm_message` antes de abrir o jogo; use `echo` para o log e deixe `pm_message` só em caminho de erro.
- Se precisar limpar: matar o pugwash pelo PID; antes, apagar `/dev/shm/portmaster/pm_input` e `pm_done`, senão `pm_finish` trava e o ES não volta.
