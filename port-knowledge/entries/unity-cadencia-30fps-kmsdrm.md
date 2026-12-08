# Unity a 30 fps com stutter apesar de CPU e GPU sobrando (SDL KMSDRM)

- Escopo observado (aparelho, firmware, backend, build e data): RG43H (RK3562, Mali-G52, painel 60 Hz), dArkOS 1.13,
  pmunity rota `android` (ua_host armhf, SDL KMSDRM, `UA_FRAME_RATE=30`), Infinitevania (Unity 2022.3.62f3 Mono), 30/11/2026.
- Como reconhecer (sintoma ou assinatura): jogo travado em 30 fps "não fluido"/stutter; o `[fps]` do log dá 31–33 fps
  (acima da trava) com quase todos os quadros `late`; perfil (`UA_PROF`) com UnityMain e render thread longe de 100%;
  os intervalos das linhas `swap` do `prof-N.txt` espalhados entre 20 e 36 ms em vez de ~33.
- Teste que distingue essa causa de outra: histograma dos intervalos `swap` do perfil
  (`python <ports>/infinitevania/scripts/swap-hist.py prof-1.txt`). Espalhado com CPU/GPU sobrando = cadência; concentrado em 33 com
  caudas de 50 = falta de folga (aí reduzir trabalho: render size, câmeras, efeitos).
- Resultado observado e implicação prática:
  - A Unity Android, sem Choreographer/Swappy (o pmunity os mantém desligados em dados de PC), cadencia o
    `targetFrameRate` por relógio e compensa quadros atrasados com quadros curtos.
  - `UA_SWAP_INTERVAL=2` é aceito (`[gl] swap interval 2: set`), mas o SDL KMSDRM ignora intervalo > 1: nada muda.
  - Correção: `vsyncpace.so` (LD_PRELOAD só no `ua_host`, que importa `SDL_GL_SwapWindow` do libSDL2). Antes de
    cada swap, lê o contador de vblank (`DRM_IOCTL_WAIT_VBLANK` em `/dev/dri/card0`, relativo 0) e espera (absoluto)
    até N=2 vblanks depois do quadro anterior. Resultado: 30,0 fps, ~2 quadros atrasados em 300 (antes, a maioria
    fora do ritmo); o usuário confirmou "ficou bem melhor".
  - Fonte: `<ports>/infinitevania/patch/vsyncpace/vsyncpace.c` (zig cc, glibc 2.17, armhf).
    Opções: `VSYNCPACE=0`, `VSYNCPACE_N`, `VSYNCPACE_CRTC`, `VSYNCPACE_LOG=1`.
- Limites e o que verificar antes de reutilizar: só faz sentido com folga (quadro < 33 ms); arquitetura do `ua_host`
  (armhf aqui; para `ua_host64` compilar aarch64); caminho SDL (no caminho fbdev o pmunity tem `UA_FB_PACE`); confira
  `[vsyncpace] 2 refreshes a frame, crtc 0` no log. Não testado em outros painéis ou com `UA_PRESENT_THREAD`.
- Fonte (projeto, arquivo, experimento ou link): `<ports>/infinitevania` (STATUS.md, `captures/prof-camfix.txt`
  antes, `captures/prof-vsyncpace.txt` depois).
