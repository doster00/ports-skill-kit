# Unity Linux x86_64 (box64) sem X11 no dArkOS: Westonpack + core4es

Origem: Beat Cop (`<ports>/beatcop`, 08/12/2026, R36S).

- Ports box64 de Unity Linux feitos para CFW com X11 (testam `DISPLAY`/`glxinfo`) não abrem no dArkOS.
  Rode pelo runtime do PortMaster `weston_pkg_0.2`: monte o squashfs em `/tmp/weston` e chame
  `$weston_dir/westonwrap.sh headless noop kiosk <modo> "$BOX64" "$GAME" ...`; no fim `westonwrap.sh cleanup` + umount.
  Launcher pronto: `<ports>/beatcop/launcher/Beat Cop.sh`.
- **Unity 5.5+ Linux exige GL core 3.2**: `crusty_glx_gl4es` (GL 2.1) faz o jogo sair com código 1 em silêncio
  (Player.log para em "OPENGL LO"); `-force-opengl` não volta. Use `crusty_glx_core4es` (shim "Core4ES", GL 3.2 sobre GLES).
  Com gl4es e render em thread, o Mono 5.5 ainda dá SIGSEGV ao listar extensões: `-force-gfx-direct`.
- **core4es (abr/2025) tem stubs que chamam `exit(1)`**: `StubN` no log + "pure virtual method called" = stub.
  Stub2 = `glGetQueryObjectui64v`, Stub3 = `glDrawBuffer`. Achar outros: símbolo `unimpl*`/referência à string
  (ADRP/ADD). Correção: cópia da lib com a função virando `ret`
  (`<ports>/beatcop/tools/patch_core4es_drawbuffer.py`) numa pasta do port, posta à frente com
  `env "LD_LIBRARY_PATH=$GAMEDIR/libs.core4es:\$LD_LIBRARY_PATH" "$BOX64" ...` (o `\$` é expandido só dentro do westonwrap).
- Teste por SSH: `timeout` mata só o bash; o jogo/weston continuam vivos e o próximo run quebra o seatd ("X connection broken").
  Encerre com `pkill -f "BeatCop.x86_6[4]"` e confira que `wp_weston`/`Xwayland` saíram antes de rodar de novo.
- Logs: saída do jogo vai para `$GAMEDIR/log.txt` (tee do launcher); Player.log em `$XDG_CONFIG_HOME/unity3d/<empresa>/<jogo>/`.
- **Entrada (08/12/2026):** o `headless` do Westonpack lê entrada (o `wp_weston` abre os `event*`, incluindo o `Fake Keyboard` do gptokeyb),
  então tecla e mouse do gptokeyb chegam à janela X. Para provar sem o usuário: `xev -id <janela> -event keyboard -event mouse`
  (janela em `xprop -root _NET_ACTIVE_WINDOW`, `DISPLAY=:0` com sudo) e escreva `struct input_event` direto no `/dev/input/eventN` do
  Fake Keyboard. `EVIOCGRAB` + soltar devolve EBUSY se outro processo agarrou o dispositivo.
- **Sem cursor na tela:** o crusty/noop não mostra o cursor de hardware do X. Jogo de mouse fica "sem controle" mesmo recebendo eventos.
  Procure `Cursor.SetCursor`/`CursorMode` no Assembly-CSharp; candidato a correção: `CursorMode.ForceSoftware` (não testado ainda no Beat Cop).
