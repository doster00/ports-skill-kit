# Tradutor Maxwell → GLSL ES: armadilhas que dão tela preta/branca

Origem: Pipistrello (Switch, Unity 2022.3 + NVN, SDK 18.3.3) no RG43H, 13/12/2026. O tradutor
(`<ports>/pipistrello/muse-handoff/pipistrello/build/shader-translator/translator.py`) vem da linhagem
Battle Chasers (Muse). Um shader com todas as instruções "suportadas" ainda pode calcular errado — o tradutor
não falha, a imagem é que sai preta ou branca.

## Como achar o shader culpado (bisseção por força seletiva)

`gen_catalog.py` aceita `BC_FORCE_MODE=red|uv|tex|color|texN` e `BC_FORCE_HASHES=<hash16,...>` (só esses
fragment shaders são forçados; `IDX` impresso mapeia índice do catálogo → hash). O log
`NVN_DRAW_PROGRAM_PROFILE ... sources=V/F target-size=WxH` dá a cadeia de passes. Ordem que funcionou:
1. vermelho no blit final → cobre a tela? (present ok);
2. vermelho no passe anterior (uber do URP) → chega? (o blit amostra certo);
3. `texN` no uber → mostra cada entrada (cena, bloom, LUT, ruído) e acha a que está preta/branca;
4. leia o GLSL do shader suspeito procurando as armadilhas abaixo.
Script pronto: `<ports>/pipistrello/scripts/forcetest.sh <tag> <modo|none> <hashes> <s>` (regenera,
compila, roda, baixa a captura e converte em PNG).

## Armadilhas confirmadas (semântica conferida no yuzu)

| Instrução | Erro | Correto | Sintoma |
|---|---|---|---|
| FMNMX | `pred ? max : min` | `pred ? min : max` (`Select(pred,min,max)`) | sRGB do uber vira `min(abs(c),1e-7)` → **preto**; bloom `max(x,65504)` → **branco** |
| FMUL32I | `Rd = Rd * imm` | `Rd = Ra * imm32` (IMAD32I/FFMA32I é que usam Rd como C) | pow 1/2,4 usa registrador errado → cor estourada |
| HSETP2 | um predicado `(lo \|\| hi)` e o 2.º como negação | sem H_AND: P = bop(lane baixa), Q = bop(lane alta); com H_AND: P = and, Q = !P | paleta/limiares com 2 dos 4 níveis |
| BRA/SSY/SYNC/PBK/BRK | descartados ("padding") | fluxo real: `switch(pc)` num laço; PBK/SSY por pilha; alvo na palavra de escalonamento (slot 4k) = instrução seguinte | todos os ramos executam em sequência; o último sobrescreve a cor |
| TEX tipo 3 (cube) | `sampler2D` + `vec2(ra,ra+1)`, LOD ignorado | `samplerCube` + `vec3(ra..ra+2)`; no host, filtros/wrap/LOD em `GL_TEXTURE_CUBE_MAP` | unidade tem o cube ligado mas o `sampler2D` lê a **2D velha da unidade** → reflexo azul/verde aleatório no material PBR (reflection probe do Unity) |
| TEX bindless `.LL/.LB` | LOD em `ra+ndim` | LOD/bias em `rb+1` (registrador seguinte ao handle; yuzu `meta_reg`) | reflexo nítido como espelho; no Unity o LOD certo é `rugosidade*6` |
| FSET | só `top` 0x588/0x489, cmp de 3 bits, sempre 1.0 | família 0x580–0x58f / 0x480–0x48f (bits 52–55 = bf/neg_b/abs_a/ftz); cmp 51:48; bf=0 → máscara `0xFFFFFFFF` | shader novo "opcode top=589" (bf=1) não traduzia |
| FCMP | ausente | `Rd = (C cmp 0) ? Ra : B`; 0x5ba reg, 0x4ba cr (B=cbuf, C=reg39), 0x53a rc | "opcode top=4ba" |
| SHFL (0xef1) | ausente | GLES sem subgrupos: aproximar com a própria lane e predicado true (aviso) | "opcode top=ef1" |
| Textura/sampler separados (Unity) | handle só do slot da textura | handle = textura de `cb2[0x168+8t]` + sampler de `cb2[0x568+8s]` | slot t sem sampler nunca fica "conhecido" → textura não ligada |

Conferir quais shaders têm desvio real antes de mexer: no Pipistrello, 31 de 32 só tinham o `BRA` de padding;
o único com `PBK/BRK` era o de sprites — justamente o que desenha o jogo 2D.

## Desempenho: não emule desvio com laço + switch no Mali (13/12/2026)

Traduzir BRA/PBK/SSY como `for(;;){ switch(pc){...} }` é correto, mas no Mali-G52 os shaders de sprite assim
custaram o jogo inteiro: Pipistrello em jogo a **5,2 q/s**, GPU 100 %, e reduzir a resolução (0,69× pixels) não
mudou nada (não era fill rate). Quando **todos os desvios são para frente** (cadeia if/else, o caso comum em
shaders de pixel art/paleta), gere código em linha reta: `int tgt_=0; if(tgt_==0){...}`, desvio = `tgt_=L;`
seguido de fechar/reabrir o guarda, e no rótulo `if(tgt_==L) tgt_=0;`. Mesmo resultado visual, **5,2 → 8 q/s** na
mesma GPU limitada (400 MHz). Laço/switch só para desvio para trás. Código: `translator.py` (`tgt_`) do Pipistrello.

Antes de otimizar, separe: (1) `NVN_DRAW_PROGRAM_PROFILE` dá draws por programa/alvo; (2) mude só a resolução e veja
se o FPS acompanha (fill) ou não (custo de shader/draw); (3) confira o térmico (`cooling_device*/cur_state`,
`devfreq/*gpu*/cur_freq`) — o RG43H a ~82 °C prende a GPU em 400–600 MHz.
