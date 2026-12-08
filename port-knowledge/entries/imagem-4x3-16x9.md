# Imagem descentralizada, cortada ou com faixas em 4:3/16:9

- Escopo: RG52 (16:9) e RG43/R36S (4:3), nov/2026.
- Colada à esquerda em 16:9 (SDL2, Killer Instinct): o jogo chama `SDL_RenderSetViewport(0,0,320,240)` a cada quadro e apaga a centralização do
  `SDL_RenderSetLogicalSize` → `kifix.so` (LD_PRELOAD) devolve a área centralizada (`<ports>/killerinstinct-fix`).
- Recomp com WidescreenFix embutido que não chega aos ganchos (NFSU2): patch no binário (`nfsu2-rg52/patch169.py`). Só 16:9.
- Unity com prefs em 1920x1080: HUD cortada → ver `unity-pmunity-armadilhas.md`.
- Jogo que desenha em base fixa (Monster Sanctuary 480x270): faixas no 4:3; `crop` cortou demais e foi revertido a pedido do usuário. Pergunte antes.
- Preencher 4:3 cortando laterais (Children of Morta `--fill`) ou letterbox nativo (NSMBW: modo "Fill" estendido, aprovado).
- Corte no painel não aparece em captura de janela: confirme com o usuário.
