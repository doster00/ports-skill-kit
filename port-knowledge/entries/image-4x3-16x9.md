# Off-center, cropped or letterboxed image in 4:3/16:9

- Scope: RG52 (16:9) and RG43/R36S (4:3), Nov 2026.
- Stuck to the left in 16:9 (SDL2, Killer Instinct): the game calls `SDL_RenderSetViewport(0,0,320,240)` every frame and erases the centering from
  `SDL_RenderSetLogicalSize` → `kifix.so` (LD_PRELOAD) returns the centered area (`<ports>/killerinstinct-fix`).
- Recomp with an embedded WidescreenFix that does not reach the hooks (NFSU2): binary patch (`nfsu2-rg52/patch169.py`). 16:9 only.
- Unity with prefs at 1920x1080: cropped HUD → see `unity-pmunity-pitfalls.md`.
- A game that draws at a fixed base (Monster Sanctuary 480x270): bars in 4:3; `crop` cut too much and was reverted at the user's request. Ask first.
- Fill 4:3 by cropping the sides (Children of Morta `--fill`) or native letterbox (NSMBW: extended "Fill" mode, approved).
- A crop on the panel does not show up in a window capture: confirm with the user.
