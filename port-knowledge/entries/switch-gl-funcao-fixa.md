# Switch NSO com OpenGL de função fixa: tela preta com 60 fps

Escopo: runtime Switch NSO do Gunbrella/Crypt Custodian/UnMetal (NextOS GPL3 + `xx_gles.h`) em GLES 3 (Mali). Medido no UnMetal, R36S, 07/12/2026.

## Sintoma
60 fps, áudio e saves ok, capturas GL (`CC_GLSHOT=1` + `XX_CAPTURE=1`) todas 0,0,0. Draws e clears existem por quadro.

## Como distinguir (5 min)
1. `GB_FBO_STATS=2 GB_DIAG_FRAME=<n>`: rastreio de binds/draws em 3 quadros (FBO do jogo ↔ FBO padrão).
2. `GB_FBO_STATS=3`: linha `GBD ... prog=` por draw. **`prog=0` em todos** = nenhum programa ativo → nada é desenhado.
3. `grep -o 'CC_GPA [^ ]*' run.log | sort -u`: se aparecem `glMatrixMode`, `glLoadIdentity`, `glVertexPointer`,
   `glColorPointer`, `glTexCoordPointer`, `glEnableClientState`, `glTexEnv*`, `*EXT` de FBO, o jogo é **GL 1.x de função fixa**
   (o `opengl` do Switch é GL completo da NVIDIA). GLES não tem pipeline fixo: o runtime precisa emular (shader único
   posição×matriz, cor×textura conforme `GL_TEXTURE_2D`/`glTexEnv`, arrays do cliente → VBO).
4. GameMaker (Gunbrella, CC) usa shaders; por isso o mesmo runtime funciona neles.

## Armadilha encontrada junto: RGB8 → RGBA8
`xx_map_sized_internal` troca `GL_RGB8` por `GL_RGBA8` (feito para o BGRA do 20XX). Com `format=GL_RGB` isso é
`GL_INVALID_OPERATION` no GLES 3: a textura fica 0x0 (`GB_RT ... real=0x0`) e o FBO incompleto. Correção (UnMetal `build.py`):
manter `GL_RGB8` quando `format == GL_RGB`. Conferido: `GB_RT tex=316 real=1280x720 fmt=0x8051`.

## Solução (UnMetal, 07/12/2026): emulação mínima, pronta para copiar
`<ports>/unmetal/src/cc/um_ff.h` + as âncoras "UnMetal (07/12)" em `src/tools/build.py` e a linha `um_ff_gpa` em
`src/cc/cc_shims.h`. O que faz:
- GPA devolve funções próprias para glMatrixMode/LoadIdentity/Rotatef/Translatef/Scalef/Ortho/Push/Pop/LoadMatrixf,
  glVertex/Color/TexCoordPointer, glEnable/DisableClientState, glTexEnvf/i, glColor4f/ub, glAlphaFunc (estado em C).
- `glEnable/glDisable(GL_TEXTURE_2D|GL_ALPHA_TEST|LIGHTING|FOG…)` não chegam ao GLES (seriam INVALID_ENUM).
- `shim_glDrawArrays` com `xx_cur_prog == 0`: copia os arrays do cliente para um VBO próprio (VAO próprio, não suja o cache
  de atributos do runtime), um programa único (MVP = projeção×modelview; MODULATE/REPLACE/DECAL/ADD; alpha test), e restaura
  programa/ARRAY_BUFFER/VAO do runtime depois.
- **`GL_QUADS` (0x7)**: o UnMetal desenha tudo com quads. GLES não tem → EBO fixo de 16384 quads (0,1,2,0,2,3) preso ao VAO
  próprio; QUAD_STRIP→TRIANGLE_STRIP, POLYGON→TRIANGLE_FAN. Sem isso, nada aparece mesmo com o shader certo.
- Diagnóstico: `UM_FF_LOG=n` imprime modo, tipos dos arrays, TexEnv e MVP dos n primeiros draws; `UM_FF=0` desliga.

## Segunda armadilha: quadro em 1/4 da tela
`xx_should_scale_bound_rt` reduz **qualquer** viewport 1280x720 para o tamanho de jogo (640x360). Se a RT do jogo não foi
reduzida (glTexImage2D com dados ≠ NULL fica 1280x720 real), o jogo desenha em 1/4 dela e a composição mostra o canto
inferior esquerdo. Correção: reduzir só no FBO 0 ou quando a textura da RT tem `rt_scaled`. Resultado: menu inteiro, 60 fps.
