# APK Unity no dtr-loader: o Unity renderiza sempre na resolução da tela — escala de render e perfil de GPU por passada

Medido no Death's Door (APK Unity 2021.3.35f1 IL2CPP, portgen `dtr-loader`), RG43H, 16/12/2026.
Projeto `<ports>/deathsdoor` (`STATUS.md`, seção "Perfil de GPU por passada + escala de render").

## Como reconhecer
- O fps não muda com `DTR_RES`/`SC_SCREEN_W` e a conclusão tentadora é "não depende de pixel". **Confira o viewport real** antes:
  o dtr-loader entrega ao Unity o `SDL_GL_GetDrawableSize` da janela KMSDRM (tela cheia) e ignora `Screen.SetResolution`
  (no Android ele passaria pelo Java). Jogos mobile costumam pedir 1/2 ou 3/4 da tela no modo "performance" e ficam em resolução cheia.
- Procure no dump IL2CPP chamadas a `Screen.SetResolution` (no Death's Door: `TouchControlConfig.ApplyPerformanceGraphics` →
  `SetHalfScreenResolution`).

## Correção (adaptador do port, `experiments/adapter/dtr-adapter.c`, funções `rs_*`)
- Interpor `SDL_GL_GetDrawableSize` (LD_PRELOAD) devolvendo o tamanho reduzido.
- No `glBindFramebuffer(..., 0)` interposto, trocar 0 por um FBO próprio (renderbuffer RGBA8 + D24S8) desse tamanho.
- Antes do swap: scissor off, `glBlitFramebuffer` LINEAR do FBO para o 0 real, restaurar; depois do swap, religar o FBO do Unity.
  Vídeo/cursor do adaptador desenham no FBO 0 real depois do blit.
- `glInvalidateFramebuffer` com `GL_COLOR/DEPTH/STENCIL` (enums da janela) traduzido para os anexos do FBO.
- Funções GL por `SDL_GL_GetProcAddress` (o libGLESv2 vem por dlopen do SDL; `dlsym(RTLD_NEXT)` = NULL).
- Death's Door: 0,5 → título 10,4–11,8 → **15,7–16,3 q/s**; 0,75 → 11,8–12,9. Depois disso o gargalo vira CPU da UnityGfx.

## Perfil de GPU por passada (sonda `gp_*` do mesmo arquivo, `DTR_GLPROF=1`)
- Contagem barata por quadro (draws, vértices, binds) e, num quadro N, `glFinish` cronometrado em cada bind de FBO; lista anexos de
  cada FBO (`glGetFramebufferAttachmentParameteriv`: tipo, bits, float/unorm) e o viewport de cada passada.
- **No Mali, `glFinish` por draw engana** quando o FBO tem MRT pesado: ~9 ms por draw independente dos vértices (resolve e recarga dos
  tiles). Meça por passada; o método por draw de [gpu-por-draw-shaders-do-jogo.md](gpu-por-draw-shaders-do-jogo.md) vale para FBO simples.
- O Unity apaga os shaders após o link: `glGetShaderSource` volta vazio. Guarde o texto no `glShaderSource` e ligue pelo `glAttachShader`.
- Sinais de jogo pesado para a Mali: G-buffer deferido (4 MRT com RGBA16F), cadeia HDR RGBA16F, sombras renderizadas 2x, ~2 M vértices.
