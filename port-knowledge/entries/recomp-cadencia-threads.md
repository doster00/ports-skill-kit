# Recompilação estática lenta ou fora de ritmo: cadência, passos só de lógica, threads e PGO

- **Escopo:** recompilações estáticas com lógica em passo fixo (60 Hz) e uma thread de render: Xbox (XBE Recomp),
  Xbox 360 (XenonRecomp, ReXGlue), Wii/GC (WiiCompiled). Os números são da NextOS em TV box, salvo indicação.
- **Como reconhecer:** FPS e velocidade da lógica andam juntos, o degrau trava em 15/20/30, a thread do jogo fica
  "pronta sem núcleo", ou uma função de espera da GPU põe jogo e render em série.
- **Cadência:**
  - Mantenha a lógica na taxa original, conferida contra uma fonte externa (vídeo do console). Desenhe 1 quadro a cada
    2–4 passos. Use crédito limitado, pulos espalhados e o primeiro quadro do mundo sempre desenhado.
  - A sobra do relógio passa para as próximas iterações: 007 FRWL, 9,27 → 12,63 fps (+36%).
  - O controlador decide pelo atraso contra a grade de 60 Hz, não pela taxa numa janela (USF4).
  - Nem todo jogo aceita lógica a 60. O Fable tem mundo fixo a 15 Hz. O Ninja Gaiden anda 1 passo por volta do laço,
    e contador de update não é velocidade: valide com deslocamento real.
- **Passo só de lógica barato (os maiores ganhos):**
  - O passe de render não roda em quadro pulado: HP2, 7,4 → 12,5 fps; ~670 draws jogados fora por passo.
  - Tarefas que só servem à imagem rodam só nos passos desenhados (mínimo 1 a cada 6, com o passo de tempo
    multiplicado): USF4, lutas de 11–14 → 24–26 fps.
  - Frameskip nativo do motor (~30 funções de render retornam cedo): Ninja Gaiden, 18,8 → 21,8.
  - A barreira de "GPU ociosa" chamada no passo só de lógica punha jogo e render em série: Tomb Raider Legend,
    8,0 → 9,5.
  - Cortar na origem (o jogo nem cria sombra, reflexo, partícula): +17% a +41% em vários jogos. Se o corte estraga a
    imagem, não é ganho.
- **Threads:**
  - Render sozinha no último núcleo e o resto nos outros. A máscara tem de ser aplicada antes de criar threads, e uma
    thread criada por outra fixada nasce fixada (Dino Crisis 3: workers do SDL presos no núcleo do jogo).
  - Menos despertares: sono não alertável inteiro (não em fatias de 2 ms), sondagem que estica para 4 ms e folga de
    temporizador de 3 ms. Indiana Jones: preempções de 2.400 → 550/s, +2 fps.
  - Workers dormem em `futex`, não em `sched_yield` (15 mil trocas/s cada). Troca de quadro em thread própria: USF4,
    15 → 23 fps.
  - Não renderam: prioridade de tempo real, `Delay(0)` curto (derrubou para 1,3 fps), espera ativa em seção crítica e
    tirar o áudio e as threads do kernel dos núcleos do jogo.
- **PGO (+3,6% a +11% neles; +13% no nosso NSMBW):** gere e use o perfil com a mesma toolchain, `llvm-profdata` e
  biblioteca de instrumentação. O perfil só é gravado no encerramento limpo. Zere o preenchimento das structs usadas
  como chave de hash de shader: com LTO/PGO, lixo de pilha virou milhares de programas (Indiana Jones a 1 fps).
- **Armadilhas de recompilação:**
  - ReXGlue/reNut: depois de remapear ganchos, refaça as chamadas diretas (`direct_calls.py --redo`/`--check`); senão,
    tela preta sem gancho nenhum rodando.
  - Thread presa numa seção crítica livre (aviso perdido): espera em fatias de 20 ms e aquisição atômica ao acordar.
  - No nosso WiiCompiled, mudar `PPC_NATIVE_OVERRIDE` exige retraduzir (ver `cpu-busca-instrucoes-pgo.md`).
- **Limites:** cada número vale para o jogo e a cena dele. O que mais se transfere é a ordem do ataque, não o ganho.
- **Fonte:** `../ref/nextos-guia-xbox.md` cap. 5.6, 5.8, 7.5–7.6, 8.2–8.3, 8.7, 8.9.
