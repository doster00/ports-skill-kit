# GPU no limite com poucos draws: medir o custo de cada draw e aliviar o shader do próprio jogo

Escopo: jogos de Switch com OpenGL/GLES sobre o runtime NextOS/20XX (GameMaker aqui) no R36S (Mali-G31, 640x360).
Medido no Gunbrella, 07/12/2026. Projeto `<ports>/gunbrella`; registro `experiments/2026-12-07-r36s-boot-e-gpu.md`.

## Como reconhecer
- `XX_PROF=1`: tempo alto em `fbo` (com a thread de apresentação do CC) ou em `swap` (sem ela). O driver espera a GPU.
- Opções de preenchimento do runtime (`XX_FRAG_MEDIUMP`, `XX_INVALIDATE_FB`, `XX_NO_DISCARD`, `XX_FBO_RGB565`) não mudam nada.
- Poucos draws por quadro (~60) e *surfaces* do tamanho do jogo: o custo está em 1–3 draws com shader pesado, não no número de passes.
- O `load` do devfreq da GPU nesse kernel mostrou 0% com a GPU saturada; não confie nele.

## Método (copiar `src/cc/gb_diag.h` + 4 âncoras do `src/tools/build.py` do Gunbrella)
- Num quadro escolhido (`GB_DIAG_FRAME`), faça `glFinish` cronometrado **antes de cada bind de FBO e de cada draw**. O tempo
  medido pertence ao que veio antes. Imprima FBO, alvo (`glGetFramebufferAttachmentParameteriv`), programa
  (`GL_CURRENT_PROGRAM`), textura da unidade 0 com tamanho/filtro (`glGetTexLevelParameteriv`) e vértices.
- Salve o fonte de cada programa (`glGetAttachedShaders` + `glGetShaderSource`): é o GLSL ES que o driver compila.
- Funções GL fora dos stubs de link: resolva por `eglGetProcAddress`.

## O que apareceu no Gunbrella e o que funcionou
| Shader do jogo | Custo | Ajuste no `glShaderSource` (`src/cc/gb_shaders.h`) | Resultado |
|---|---|---|---|
| troca de paleta: laço de 32 leituras por pixel | ~20 ms | alfa 0 pula o laço (a saída não depende dele); laço reverso com `break` = mesmo "último casamento" | **idêntico**, 2,7 ms |
| bloom: 24 iterações × 2 leituras | ~36 ms | menos amostras (`Quality` 24 → 8) ou bloom preto (como `XX_DISABLE_BLOOM` do 20XX) | Q8: 13 ms, imagem praticamente igual |
| névoa de ruído de valor (quad em tela cheia, textura 1x1) | ~27 ms | tirar oitavas finas e trocar pela média (0,5 × peso) | 4 de 6 ruídos: título/jogo +~15% |

- **Não renderam:** reaproveitar chamadas repetidas de `noise()` (o compilador do Mali já funde funções puras) e trocar o hash com
  `cos` por mul/fract. Antes de otimizar a conta, confirme com o tempo por draw que ela é o custo.
- Substitua só com âncora única, e restaure o texto original se alguma parte falhar. Deixe o aproximado atrás de variável;
  o que for idêntico por construção pode ficar ligado.

## Calor no R36S
- Ocioso, o R36S fica em 62–67 °C; com a GPU cheia passa de 80 °C em ~2 min. Aí o `port_clocks.py` (Infernax) recua para 400 MHz.
  GPU 520 + CPU com teto 1008 MHz (21,5 fps) não superou os governadores do sistema (21,9).
- Medidas em sequência enganam: compare em execuções longas iguais a partir da mesma temperatura
  (`ports/gunbrella/scripts/matrix.sh`, temperatura e clock da GPU no `mem.log`).

## Outras lições do mesmo port
- NSZ com a tabela de strings PFS0 sem `\0` final: `nsz2nsp.py` e `swpkg.py` corrigidos (`tools/switch`).
- Applet Controller Support **versão 8** (`ZERO_CONTROLLER_SUPPORT_CONTRACT_REQUIRED detail=0x8`): mesmo layout da 7.
- Código copiado de outro port com endereço fixo do main dele (`CC_STEPS` lia `0xb1d010c`): procure `0x[0-9a-f]{6,}` no build.py antes do 1.º boot.
