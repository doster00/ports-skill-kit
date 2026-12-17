# Switch NSO with fixed-function OpenGL: black screen at 60 fps

Scope: Switch NSO runtime of Gunbrella/Crypt Custodian/UnMetal (NextOS GPL3 + `xx_gles.h`) on GLES 3 (Mali). Measured on UnMetal, R36S, 2026-12-07.

## Symptom
60 fps, audio and saves ok, GL captures (`CC_GLSHOT=1` + `XX_CAPTURE=1`) all 0,0,0. Draws and clears exist every frame.

## How to tell (5 min)
1. `GB_FBO_STATS=2 GB_DIAG_FRAME=<n>`: trace of binds/draws over 3 frames (game FBO ↔ default FBO).
2. `GB_FBO_STATS=3`: a `GBD ... prog=` line per draw. **`prog=0` on all** = no active program → nothing is drawn.
3. `grep -o 'CC_GPA [^ ]*' run.log | sort -u`: if `glMatrixMode`, `glLoadIdentity`, `glVertexPointer`,
   `glColorPointer`, `glTexCoordPointer`, `glEnableClientState`, `glTexEnv*`, FBO `*EXT` appear, the game is **fixed-function GL 1.x**
   (the Switch `opengl` is NVIDIA's full GL). GLES has no fixed pipeline: the runtime must emulate it (a single shader
   position×matrix, color×texture according to `GL_TEXTURE_2D`/`glTexEnv`, client arrays → VBO).
4. GameMaker (Gunbrella, CC) uses shaders; that is why the same runtime works on them.

## Trap found along the way: RGB8 → RGBA8
`xx_map_sized_internal` swaps `GL_RGB8` for `GL_RGBA8` (done for 20XX's BGRA). With `format=GL_RGB` this is
`GL_INVALID_OPERATION` in GLES 3: the texture ends up 0x0 (`GB_RT ... real=0x0`) and the FBO incomplete. Fix (UnMetal `build.py`):
keep `GL_RGB8` when `format == GL_RGB`. Verified: `GB_RT tex=316 real=1280x720 fmt=0x8051`.

## Solution (UnMetal, 2026-12-07): minimal emulation, ready to copy
`<ports>/unmetal/src/cc/um_ff.h` + the "UnMetal (07/12)" anchors in `src/tools/build.py` and the `um_ff_gpa` line in
`src/cc/cc_shims.h`. What it does:
- GPA returns own functions for glMatrixMode/LoadIdentity/Rotatef/Translatef/Scalef/Ortho/Push/Pop/LoadMatrixf,
  glVertex/Color/TexCoordPointer, glEnable/DisableClientState, glTexEnvf/i, glColor4f/ub, glAlphaFunc (state kept in C).
- `glEnable/glDisable(GL_TEXTURE_2D|GL_ALPHA_TEST|LIGHTING|FOG…)` do not reach GLES (they would be INVALID_ENUM).
- `shim_glDrawArrays` with `xx_cur_prog == 0`: copies the client arrays into its own VBO (own VAO, does not dirty the runtime's
  attribute cache), a single program (MVP = projection×modelview; MODULATE/REPLACE/DECAL/ADD; alpha test), and restores the
  runtime's program/ARRAY_BUFFER/VAO afterwards.
- **`GL_QUADS` (0x7)**: UnMetal draws everything with quads. GLES has none → a fixed EBO of 16384 quads (0,1,2,0,2,3) bound to the own
  VAO; QUAD_STRIP→TRIANGLE_STRIP, POLYGON→TRIANGLE_FAN. Without this, nothing shows even with the right shader.
- Diagnostics: `UM_FF_LOG=n` prints mode, array types, TexEnv and MVP of the first n draws; `UM_FF=0` turns it off.

## Second trap: frame at 1/4 of the screen
`xx_should_scale_bound_rt` shrinks **any** 1280x720 viewport to the game size (640x360). If the game's RT was not
shrunk (glTexImage2D with data ≠ NULL stays a real 1280x720), the game draws in 1/4 of it and the composite shows the lower
left corner. Fix: shrink only on FBO 0 or when the RT texture has `rt_scaled`. Result: full menu, 60 fps.
