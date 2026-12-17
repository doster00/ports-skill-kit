# Xbox 360 recompilation (ReXGlue) on dArkOS via kmsdrm: lessons from Torchlight 1

Port: `<ports>/torchlight1` (STATUS.md, scripts/, src/patches/). Playable on the RG43H on 2026-12-15.

## Video: SDL3 kmsdrm + OGRE GLES2 adopting SDL's EGL context
- SDL3 in the SDK needs `SDL_KMSDRM ON`, `SDL_OPENGLES ON`, `SDL_KMSDRM_SHARED OFF`. **Pitfall:** a patch in the SDK
  series opens an `else()` in `thirdparty/CMakeLists.txt`; the block inserted there had no effect ("kmsdrm not
  available"). Put the block before `# Disable dummy drivers` and confirm with `strings librexruntime.so | grep -c KMSDRM_`.
- OGRE (EGL "X11") has no GBM platform: create the context with `SDL_GL_CreateContext` and make OGRE adopt the current
  display/surface/context (`currentGLContext=true`), with frame swapping done by `SDL_GL_SwapWindow`
  (patch `ogre-tl1-kmsdrm-current-context.patch`). Do not call `initialiseExtensions` without a display, nor `eglTerminate`.

## Launcher in ES
- **Do not stop EmulationStation inside the launcher**: the launcher is a child of ES and dies with it (black screen, nothing runs).
- The game runs as root: `pkill` as ark fails; use `sudo kill`. Select+Start: `tools/device/exitwatch.py "$GAMEDIR/build/bin" torchlight &`.

## Controller
- SDL used the **built-in** map (`a:b0,b:b1,x:b2,y:b3` for `rk3562-joystick`), not the one in `/opt/inttools/gamecontrollerdb.txt`
  (`a:b1,b:b0…`). Check the `SDL Controller 0:` line in the log before changing anything. For A/B/X/Y by Xbox position:
  `SDL_GAMECONTROLLERCONFIG="1900a4dd726b333536322d6a6f797300,rk3562-joystick,a:b1,b:b0,x:b3,y:b2,..."`.

## Xbox keyboard (XamShowKeyboardUI)
- The SDK opens an ImGui box that only accepts a physical keyboard. I replaced the `InputText` with a grid of keys navigable by
  the controller (`scripts/sdk_kmsdrm_edit.py`, marker "TL1 OSK"); it works for any ReXGlue game. Alternative: `TL1_KEYBOARD_TEXT`.

## Data
- STFS package (LIVE/CON) without an extension: `scripts/stfs_extract.py <package> <destination>` (bits: 0x80 = folder, 0x40 = contiguous blocks).
- Russian text came from a package with a translation embedded in `pak.zip`; the original "World" package fixed it.
