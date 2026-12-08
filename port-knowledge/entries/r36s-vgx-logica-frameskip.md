# Velocidade da lógica e taxa de apresentação no R36S

Na recompilação WiiCompiled do Mario Wii com VGX, os ensaios no título registraram uma thread do jogo perto de ocupar um núcleo. Reduzir a resolução ou desligar vsync teve pouco efeito. Aumentar frameskip reduziu a taxa de imagens sem melhorar a taxa de passos estimada. PGO melhorou a apresentação no título em cerca de 14%, mas o ganho em partida ainda precisa ser medido no mesmo build.

Separe fotos apresentadas por segundo de passos de lógica por segundo. Em recompilações com frameskip, use um contador da lógica ou uma medida do tempo de jogo para confirmar a velocidade real. Registre temperatura, frequência e teto junto da captura. No Mundo 1-1, com um build anterior, a CPU caiu de 1248 para 1008 MHz durante o perfil, o que pode confundir um A/B curto. Compare a mesma cena e a mesma faixa térmica.

Fonte local: `<ports>/nsmbw-recomp/rg43h/ESTADO-VGX.md`, seções 0.5–0.12, e perfil `rg43h/vgx-tools/out/r36s-world-1-1-378519ae/`. Os números dependem do build e do aparelho medidos.

Coleta posterior em fase no PGO `4f203433`: 36,08 passos/s pelo contador de `dSys_c::execute` e 18,08 imagens/s. A CPU esteve a 1296 MHz em 56 de 59 amostras. O perfil distinguiu a thread do jogo (63,6% de um núcleo) do renderizador (67,5%). Selecionar a thread apenas por ciclos teria dado o resultado do renderizador. Investigue as duas pilhas e meça esperas antes de apontar qual estágio limita a lógica. Evidência em `rg43h/vgx-tools/out/r36s-pgo-4f203433-live/` no mesmo projeto.

## Quantização no retrace escondida pelo áudio (29/11/2026)

Com battery saver (um quadro desenhado a cada dois passos), o título ficou em 20,0 imagens/s = 40 passos/s: os passos
alternam exatamente 1 retrace (sem desenho) e 2 retraces (com desenho). O sono em `VI_HLE_WaitForNextRetracePoll`
media 0, o que parecia dizer "sem quantização". Mas o `main` esperava o retrace a cada passo numa fila, e essa espera
era preenchida pelo laço ocioso do agendador rodando o callback de áudio (código do jogo). **Para ver quantização, conte
retraces por passo e o intervalo entre passos (logger chamado em `dSys_c::execute`), não só o sono do agendador.**
Consequência: a taxa estável é 20 ou 30; ganhos pequenos não aparecem até o par de passos caber em 2 retraces.

## Render limitado por cópias do EFB numa GPU de tiles (Mali-G31)

No vgx (GLES), 75% da thread de render estava dentro da `libmali` e `CopyTex` respondia por ~40% dela. `GXV_GLSTATS`
mostrou 46 trocas de alvo por quadro. Decodificando a FIFO (registrador BP `0x52` com retângulo `0x49/0x4A`), o NSMBW
faz 28 cópias 32x32 por quadro: os tiles animados. Cada cópia fechava a cena do EFB, e cada limpeza abria outra; numa
GPU de tiles isso grava e recarrega o framebuffer inteiro. Agrupar as cópias seguidas sem draw entre elas (todas as
cópias, depois os blits no atlas, depois as limpezas; `GXV_COPYRUN=1`) deu +4% no título. Para outro jogo GX no vgx:
rode `GXV_GLSTATS` e conte cenas por quadro antes de culpar a CPU do jogo.

Depois do agrupamento, as 20 cópias 32x32 ainda custavam 13–14 ms por quadro (cronometradas no backend), ~0,7 ms
cada, no blob Mali-G31 do dArkOS (R36S): o custo de uma troca de alvo de render nesse driver é fixo e alto, quase
independente do tamanho. Conte trocas de alvo, não pixels. Um pool de FBOs maior (sem re-anexar texturas) não mudou
nada. Faltas de TLB eram ≤2% dos ciclos (e o kernel 4.4 do R36S não tem páginas grandes). Fazer as cópias com
`glCopyTexSubImage2D` em vez de um quad desenhado foi um pouco mais caro (~0,75 ms cada). Meia resolução de render
(`GXV_RENDER_SIZE=320x264`) deu +10% numa fase (22,1 contra 20,0 imagens/s), mas a imagem esticada para 640x480 fica
serrilhada demais para o dono, e o SoC passou a esquentar até 84 °C com quedas a 1008 MHz.

Descartado com medida: decodificar a FIFO numa thread GX própria. O jogo chama `GXDrawDone` duas vezes por passo e
espera; a thread GX só passa a esperar o render no lugar dele (18,1–18,7 contra 19,4 imagens/s). Vsync desligado e
3 quadros em voo também não mudaram nada. Evidência: `rg43h/vgx-tools/out/r36s-copyrun-8cf9aeeb/RESULTADO.md` e
`ESTADO-VGX.md` seção 0.14.
