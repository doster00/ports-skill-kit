# Teste no console que se restaura sozinho

## A regra

**Todo teste no console tem limite de tempo próprio e restaura o
EmulationStation sozinho, no próprio console, mesmo se o SSH ou o túnel
caírem.** Nunca dependa do SSH para trazer o menu de volta. Um teste que deixa
o console em tela preta e precisa de reboot por botão é um teste errado.

## Como fazer

- Lance o jogo desacoplado do SSH (`systemd-run` com `timeout`, ou `nohup` +
  `timeout`), com o tempo limite dentro do comando que roda no console.
- A restauração do ES é garantida no console: launcher que relança o ES ao
  sair, ou unidade `systemd-run` com `ExecStopPost` religando o ES — mesmo em
  erro, OOM ou timeout. O padrão usado nos ports do autor é o do `Olija.sh` /
  Blade Chimera: o launcher se relança via `systemd-run --unit=...` com
  `ExecStopPost=+/bin/systemctl start emulationstation`.
- Verifique a restauração **depois de saída limpa e depois de timeout forçado**:
  `ps` do ES + `systemctl is-active emulationstation`.
- Arquivo vazio `keepes` na pasta do port desliga o fechar/reabrir do ES, se o
  usuário quiser.
- Faça backup da configuração antes do teste e restaure se ele falhar ou
  terminar cedo. Nunca sobrescreva um `.sh` que está rodando: grave em
  temporário e faça `mv`.

## Antes de trocar configuração, meça o gargalo

- **Nomeie o gargalo com números antes de mudar qualquer ajuste:** tempo por
  quadro e sua divisão (draw/FBO/swap), RAM disponível, RSS, thread que
  satura, temperatura.
- **Uma variável por vez**, em testes cronometrados, com a última configuração
  estável como base. Rejeite mudança que trave o console, bata no piso de
  memória ou piore o FPS.
- Confira se o sintoma segue uma cena ou um overlay específico antes de culpar
  resolução, textura ou memória — meça aquela cena sozinha, em duas resoluções.
  Lentidão que não muda com a resolução não é custo de render.
- Pare de repetir um ajuste que os testes medidos mostram não ter efeito e vá
  para o custo medido fora dele.

## Casos medidos (dez/2026)

- **Dredge (RG43H, portgen):** menu 20,2 fps, cidade 13–15 fps. Baixar a
  resolução 1024x768 → 640x480 não ganhou FPS; CPU em performance deu +1,5
  fps; texturas 16 bits não ganharam nada. `perf` mostrou o muro: custo de CPU
  por draw call no driver Mali (`UnityGfxDeviceW` 42,7% da CPU; código do jogo
  só 3,4%; GPU a 55%, não saturada). Melhor com config: menu 22,7 fps, cidade
  ~17 fps (`renderResolution=0` + sombra 0 + `fps60`). Metas de 25 fps
  (inicial) e 30 fps (ideal) **não foram atingidas com config** — só menos draw
  calls por quadro ou hardware mais forte chegariam lá.
- **Blade Chimera (R36S, Switch/OpenGL):** título ~60 fps, gameplay 40–52 fps,
  mas a dica de tutorial cai para 8–12 fps nas duas resoluções (640x360 e
  480x270) — o custo é CPU do jogo/runtime fora do desenho (~90 ms/quadro
  fora de draw/FBO), não render, textura ou RAM. `CC_TEX_HALF=0` deixa a fonte
  legível, mas o jogo fecha pelo piso de memória mesmo com o ES fechado;
  960x540 dá ~9 fps e é inviável. Configuração estável: `CC_TEX_HALF=1`,
  640x360.
- **Tela preta em teste sem limite próprio:** em 09/12/2026, uma preparação de
  teste parou o ES e o túnel caiu — o console ficou em tela preta sem nada
  rodando e só voltou com reboot por botão. Foi o que motivou esta regra.
