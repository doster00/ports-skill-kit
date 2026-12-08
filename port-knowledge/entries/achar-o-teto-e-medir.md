# Otimização sem efeito: antes descobrir quem limita (thread do jogo, render ou GPU) e medir direito

- **Escopo:** método dos guias NextOS (Xbox e PS2/GC/Wii, `../ref/`). Foi medido por eles em TV box Amlogic (A53 + Mali-450 ou
  Mali-G31 MP1) e conferido em parte no nosso NSMBW/vgx no R36S (G31 MP2). Vale para qualquer recompilação ou loader com
  uma thread de jogo e outra de render.
- **Como reconhecer:** otimizações de CPU rendem 0–3%, a taxa fica num degrau fixo (20/30) ou o ganho some entre uma
  rodada e outra. No Rayman Origins deles, semanas de trabalho de CPU deram 0–3%. A causa eram texturas sem mipmap
  saturando a banda.
- **Testes que separam as três causas:**
  - GPU: uma chave que reduz cada draw a 1 pixel, ou troca toda textura por 1x1. Se a taxa sobe muito, o limite é a GPU.
    Uma sonda de fence separa o tempo da GPU do tempo ocupado da thread de render.
  - Driver: não emitir draws.
  - Thread do jogo: cronômetro por função do laço principal e o rastro das esperas (trabalhando × esperando). Se a soma
    da CPU das duas threads dá o tempo do quadro, elas estão em série.
  - Função candidata: compare isolada com a original, exigindo saída idêntica bit a bit, e meça no processador real.
    No guia, um candidato perdeu 7% no QEMU e ganhou 6,7% no A53.
- **Onde fica o limite no Mali-G31 (medido por eles):** com GLES, o render (Black: render 30 ms, jogo 18 ms por quadro).
  Com Vulkan, a GPU e depois as esperas. No Mali-450, quase sempre a thread do jogo. No nosso NSMBW no R36S também é o
  render (`r36s-vgx-logica-frameskip.md`).
- **Régua de medida:**
  - ABBA: medir A, B, B, A na mesma cena. Ganho de uma rodada só não conta. O ruído deles foi de ±0,7 ms (Sea of Stars,
    Vulkan) e de até ±30% entre aberturas (Driver).
  - Confira no log se a chave foi aplicada: três rodadas do Batman Begins deles rodaram sem as chaves.
  - Meça a cena certa. Menu, pausa, vídeo e câmera lenta de morte falsificam a velocidade.
  - Registre a **frequência da GPU e a temperatura** em toda medida. No G31 do S4, a GPU ficou presa em 400 MHz
    (utilização lida sempre 0) e caiu de 800 para 400 MHz depois de aquecer, sem voltar até reiniciar: a mesma luta deu
    23,4 × 13,2 fps. Só compare A com B na mesma frequência.
  - Portão de resfriamento somente leitura: espere ≤70 °C por até 240 s, com no máximo 150 MiB de swap. A 83 °C a CPU
    deles caiu para 1 GHz. O nosso `cmpbin2.sh` espera <62 °C.
  - Deixe captura de tela e leitura de pixels fora da janela de medida; no Ratatouille deles, a captura causava os picos.
  - Regra deles: resolução interna nunca abaixo de 640 de largura, nem para medir.
  - A memória também derruba FPS: cerca de 16 mil buffers GL vivos dão erro 1285 num aparelho de 850 MB.
- **Fatos do Mali-G31 com GLES (medidos por eles):**
  - `mediump` no vertex shader estoura a geometria 3D sem erro no log, porque o G31 respeita os 10 bits. Use `highp` no
    vértice e `mediump` no fragmento (FP16, rápido).
  - O driver responde "OpenGL ES 3.2" mesmo num contexto ES 2. A string de versão não diz que contexto foi criado.
  - O cache de binário de programa funcionou no S4 (driver r37) e não no R36T RK3326: 22,7 s de compilação a cada abertura.
  - Fable no R36T: libs com `patchelf`; `LD_LIBRARY_PATH` só no processo do jogo, porque exportado no script inteiro deu
    "Bus error" em `sleep`/`rm`; EGL/GLES/GBM apontadas para `libMali.so`; `SDL_KMSDRM_ATOMIC=0` contra
    "Failed to issue atomic commit on pageflip".
- **Limites:** os números são de outro hardware (TV box na tomada). Portátil com bateria esquenta e baixa o clock de
  outro jeito. Use o método e meça de novo no aparelho.
- **Fonte:** `../ref/nextos-guia-xbox.md` cap. 1.6, 5.7, 7.1, 8.1, 8.8; `../ref/nextos-guia-ps2-gc-wii.txt` (regras de
  medida); NSMBW `<ports>/nsmbw-recomp/rg43h/ESTADO-VGX.md` 0.14–0.15.
