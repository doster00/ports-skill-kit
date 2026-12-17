# Select+Start não fecha o jogo

- Escopo: dArkOS em RG52/RG43H/V e R36S; ports pmunity (ua_host), recomps, Wine. Visto em Moonlighter, Graveyard Keeper,
  Children of Morta, Cult of the Lamb, Haiku, Diablo II, Burnout 3, NFSU2, Red Dead Revolver (nov/2026).
- Como reconhecer: o combo não faz nada; ou o gptokeyb roda mas não acha o processo.
- Causas e testes:
  1. **Select duplicado no mapa do PortMaster** (`guide:b8` e `back:b8`): o gptokeyb2 não reconhece o combo. Correção:
     tirar o `guide` duplicado de `/tmp/gamecontrollerdb.txt` e de `SDL_GAMECONTROLLERCONFIG` no launcher (NFSU2, RDR Revolver, Animal Well do bread no RG43H).
     Se o combo continuar morto, confira com o jogo aberto se há `gptokeyb2` em `ps`: no Animal Well do bread (RG43H, 03/12)
     não havia, e só o `exitwatch.py` (caso 3; cópia que acha o processo por `/proc/PID/exe`: `animal-well/port/bread/`) resolveu.
  2. **Processo se renomeia** (`sdl-main`, `guest-main`): gptokeyb mata por nome → `gptokeyb -1 "sdl-main"` (Burnout 3).
  3. **Solução geral: vigia evdev próprio** `exitwatch.py` (lê BTN_SELECT+BTN_START direto do `/dev/input`, manda SIGTERM
     no processo do jogo, SIGKILL se preciso). Cópias prontas: `<ports>/moonlighter/exitwatch.py`,
     `haiku/exitwatch.py`, `undermine/exitwatch.py`, `enterthegungeon/exitwatch.py`, `diablo2-rus-darkos` (exitwatch-d2), `nfsc-carbon-fix` (XBE recomp, com retirada do `guide:bN` do SELECT).
     Chame pelo launcher em segundo plano e mate-o na saída.
  4. Só vigiar a saída, sem teclado virtual: `LD_PRELOAD= $GPTOKEYB "$(basename "$BIN")" &` sem `-c` (Killer Instinct).
- Padrão preferido pelo usuário nesses consoles: Select segurado + Start (RDR Revolver: Start 2×).
- Limites: Rewired no Unity precisa de `UA_KEYMAP=select:back` para o Select chegar ao jogo. Teste físico confirma; injeção não basta.
- Para launcher gerado pelo pmunity, exemplo de integração em `<ports>/bo-teal-lotus/scripts/patch-hotkey.py`. O pacote de atualização leva só o launcher e o vigia. O trap espera o vigia terminar e mantém a restauração do decodificador e de `pm_message_end`. Validado localmente em Bō, teste físico pendente.
