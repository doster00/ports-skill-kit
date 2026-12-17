# Maxwell → GLSL ES translator: pitfalls that give a black/white screen

Origin: Pipistrello (Switch, Unity 2022.3 + NVN, SDK 18.3.3) on the RG43H, 2026-12-13. The translator
(`<ports>/pipistrello/muse-handoff/pipistrello/build/shader-translator/translator.py`) comes from the
Battle Chasers (Muse) lineage. A shader whose instructions are all "supported" can still compute wrongly: the translator
does not fail, the image just comes out black or white.

## How to find the culprit shader (bisection by selective forcing)

`gen_catalog.py` accepts `BC_FORCE_MODE=red|uv|tex|color|texN` and `BC_FORCE_HASHES=<hash16,...>` (only those
fragment shaders are forced; the printed `IDX` maps catalog index → hash). The log
`NVN_DRAW_PROGRAM_PROFILE ... sources=V/F target-size=WxH` gives the chain of passes. Order that worked:
1. red on the final blit → does it cover the screen? (present ok);
2. red on the previous pass (URP uber) → does it arrive? (the blit samples correctly);
3. `texN` in the uber → shows each input (scene, bloom, LUT, noise) and finds the black/white one;
4. read the suspect shader's GLSL looking for the pitfalls below.
Ready script: `<ports>/pipistrello/scripts/forcetest.sh <tag> <mode|none> <hashes> <s>` (regenerates,
compiles, runs, downloads the capture and converts it to PNG).

## Confirmed pitfalls (semantics checked against yuzu)

| Instruction | Mistake | Correct | Symptom |
|---|---|---|---|
| FMNMX | `pred ? max : min` | `pred ? min : max` (`Select(pred,min,max)`) | uber sRGB becomes `min(abs(c),1e-7)` → **black**; bloom `max(x,65504)` → **white** |
| FMUL32I | `Rd = Rd * imm` | `Rd = Ra * imm32` (IMAD32I/FFMA32I are the ones that use Rd as C) | pow 1/2.4 uses the wrong register → blown-out color |
| HSETP2 | one predicate `(lo \|\| hi)` and the 2nd as its negation | without H_AND: P = bop(low lane), Q = bop(high lane); with H_AND: P = and, Q = !P | palette/thresholds with 2 of 4 levels |
| BRA/SSY/SYNC/PBK/BRK | dropped ("padding") | real flow: `switch(pc)` in a loop; PBK/SSY via stack; target in the scheduling word (slot 4k) = next instruction | all branches execute in sequence; the last one overwrites the color |
| TEX type 3 (cube) | `sampler2D` + `vec2(ra,ra+1)`, LOD ignored | `samplerCube` + `vec3(ra..ra+2)`; on the host, filters/wrap/LOD on `GL_TEXTURE_CUBE_MAP` | the unit has the cube bound but the `sampler2D` reads the unit's **stale 2D** → random blue/green reflection on the PBR material (Unity reflection probe) |
| Bindless TEX `.LL/.LB` | LOD in `ra+ndim` | LOD/bias in `rb+1` (register after the handle; yuzu `meta_reg`) | mirror-sharp reflection; in Unity the right LOD is `roughness*6` |
| FSET | only `top` 0x588/0x489, 3-bit cmp, always 1.0 | family 0x580–0x58f / 0x480–0x48f (bits 52–55 = bf/neg_b/abs_a/ftz); cmp 51:48; bf=0 → mask `0xFFFFFFFF` | new shader "opcode top=589" (bf=1) was not translated |
| FCMP | missing | `Rd = (C cmp 0) ? Ra : B`; 0x5ba reg, 0x4ba cr (B=cbuf, C=reg39), 0x53a rc | "opcode top=4ba" |
| SHFL (0xef1) | missing | GLES has no subgroups: approximate with the lane itself and predicate true (warning) | "opcode top=ef1" |
| Separate texture/sampler (Unity) | handle only from the texture slot | handle = texture from `cb2[0x168+8t]` + sampler from `cb2[0x568+8s]` | slot t without a sampler is never "known" → texture not bound |

Check which shaders really have branches before touching anything: in Pipistrello, 31 of 32 only had the padding `BRA`;
the only one with `PBK/BRK` was the sprite one, which is exactly the one that draws the 2D game.

## Performance: do not emulate branches with loop + switch on Mali (2026-12-13)

Translating BRA/PBK/SSY as `for(;;){ switch(pc){...} }` is correct, but on the Mali-G52 sprite shaders built that way
cost the whole game: Pipistrello in game at **5.2 fps**, GPU 100%, and reducing resolution (0.69x pixels) changed
nothing (not fill rate). When **all branches are forward** (an if/else chain, the common case in
pixel-art/palette shaders), generate straight-line code: `int tgt_=0; if(tgt_==0){...}`, branch = `tgt_=L;`
followed by closing/reopening the guard, and at the label `if(tgt_==L) tgt_=0;`. Same visual result, **5.2 → 8 fps** on the
same limited GPU (400 MHz). Loop/switch only for backward branches. Code: Pipistrello `translator.py` (`tgt_`).

Before optimizing, separate: (1) `NVN_DRAW_PROGRAM_PROFILE` gives draws per program/target; (2) change only the resolution and see
whether FPS follows (fill) or not (shader/draw cost); (3) check thermals (`cooling_device*/cur_state`,
`devfreq/*gpu*/cur_freq`): the RG43H at ~82 °C pins the GPU at 400–600 MHz.
