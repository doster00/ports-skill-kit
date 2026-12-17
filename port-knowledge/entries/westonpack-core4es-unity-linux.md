# Unity Linux x86_64 (box64) without X11 on dArkOS: Westonpack + core4es

Origin: Beat Cop (`<ports>/beatcop`, 2026-12-08, R36S).

- box64 Unity Linux ports made for CFWs with X11 (they test `DISPLAY`/`glxinfo`) do not open on dArkOS.
  Run through PortMaster's `weston_pkg_0.2` runtime: mount the squashfs at `/tmp/weston` and call
  `$weston_dir/westonwrap.sh headless noop kiosk <mode> "$BOX64" "$GAME" ...`; at the end `westonwrap.sh cleanup` + umount.
  Ready launcher: `<ports>/beatcop/launcher/Beat Cop.sh`.
- **Unity 5.5+ Linux requires GL core 3.2**: `crusty_glx_gl4es` (GL 2.1) makes the game exit with code 1 silently
  (Player.log stops at "OPENGL LO"); `-force-opengl` does not bring it back. Use `crusty_glx_core4es` (the "Core4ES" shim, GL 3.2 over GLES).
  With gl4es and threaded rendering, Mono 5.5 still SIGSEGVs when listing extensions: `-force-gfx-direct`.
- **core4es (Apr 2025) has stubs that call `exit(1)`**: `StubN` in the log + "pure virtual method called" = stub.
  Stub2 = `glGetQueryObjectui64v`, Stub3 = `glDrawBuffer`. To find others: symbol `unimpl*`/reference to the string
  (ADRP/ADD). Fix: a copy of the lib with the function turned into `ret`
  (`<ports>/beatcop/tools/patch_core4es_drawbuffer.py`) in a port folder, put first with
  `env "LD_LIBRARY_PATH=$GAMEDIR/libs.core4es:\$LD_LIBRARY_PATH" "$BOX64" ...` (the `\$` is expanded only inside westonwrap).
- Test over SSH: `timeout` kills only bash; the game/weston stay alive and the next run breaks seatd ("X connection broken").
  End with `pkill -f "BeatCop.x86_6[4]"` and check that `wp_weston`/`Xwayland` are gone before running again.
- Logs: game output goes to `$GAMEDIR/log.txt` (launcher tee); Player.log in `$XDG_CONFIG_HOME/unity3d/<company>/<game>/`.
- **Input (2026-12-08):** Westonpack's `headless` reads input (`wp_weston` opens the `event*` devices, including gptokeyb's `Fake Keyboard`),
  so gptokeyb's key and mouse reach the X window. To prove it without the user: `xev -id <window> -event keyboard -event mouse`
  (window from `xprop -root _NET_ACTIVE_WINDOW`, `DISPLAY=:0` with sudo) and write a `struct input_event` straight to the Fake Keyboard's
  `/dev/input/eventN`. `EVIOCGRAB` + release returns EBUSY if another process grabbed the device.
- **No cursor on screen:** crusty/noop does not show X's hardware cursor. A mouse-driven game feels "uncontrollable" even while receiving events.
  Look for `Cursor.SetCursor`/`CursorMode` in Assembly-CSharp; candidate fix: `CursorMode.ForceSoftware` (not yet tested on Beat Cop).
