# Recompilação Xbox 360 (ReXGlue) no dArkOS por kmsdrm — lições do Torchlight 1

Port: `<ports>/torchlight1` (STATUS.md, scripts/, src/patches/). Jogável no RG43H em 15/12/2026.

## Vídeo: SDL3 kmsdrm + OGRE GLES2 adotando o contexto EGL do SDL
- SDL3 no SDK precisa de `SDL_KMSDRM ON`, `SDL_OPENGLES ON`, `SDL_KMSDRM_SHARED OFF`. **Armadilha:** um patch da
  série do SDK abre um `else()` no `thirdparty/CMakeLists.txt`; o bloco inserido ali ficou sem efeito ("kmsdrm not
  available"). Coloque o bloco antes de `# Disable dummy drivers` e confirme com `strings librexruntime.so | grep -c KMSDRM_`.
- A OGRE (EGL "X11") não tem plataforma GBM: crie o contexto com `SDL_GL_CreateContext` e faça a OGRE adotar o
  display/surface/contexto atuais (`currentGLContext=true`), com a troca de quadros feita por `SDL_GL_SwapWindow`
  (patch `ogre-tl1-kmsdrm-current-context.patch`). Não chamar `initialiseExtensions` sem display nem `eglTerminate`.

## Lançador no ES
- **Não pare o EmulationStation dentro do lançador**: o lançador é filho do ES e morre junto (tela preta, nada roda).
- Jogo roda como root: `pkill` como ark falha; use `sudo kill`. Select+Start: `tools/device/exitwatch.py "$GAMEDIR/build/bin" torchlight &`.

## Controle
- O SDL usou o mapa **embutido** (`a:b0,b:b1,x:b2,y:b3` para `rk3562-joystick`), não o de `/opt/inttools/gamecontrollerdb.txt`
  (`a:b1,b:b0…`). Confira a linha `SDL Controller 0:` no log antes de trocar. Para A/B/X/Y pela posição Xbox:
  `SDL_GAMECONTROLLERCONFIG="1900a4dd726b333536322d6a6f797300,rk3562-joystick,a:b1,b:b0,x:b3,y:b2,..."`.

## Teclado do Xbox (XamShowKeyboardUI)
- O SDK abre uma caixa ImGui que só aceita teclado físico. Substituí o `InputText` por uma grade de teclas navegável pelo
  controle (`scripts/sdk_kmsdrm_edit.py`, marcador "TL1 OSK"); serve para qualquer jogo ReXGlue. Alternativa: `TL1_KEYBOARD_TEXT`.

## Dados
- Pacote STFS (LIVE/CON) sem extensão: `scripts/stfs_extract.py <pacote> <destino>` (bits: 0x80 = pasta, 0x40 = blocos contíguos).
- Textos em russo vinham de um pacote de torrent com tradução embutida no `pak.zip`; o pacote "World" original resolveu.
