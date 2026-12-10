# Procedência de código — a regra do NextOS

## O caso que motivou a regra

No port do **Blade Chimera** (dez/2026), o agente precisou do código do adaptador
NextOS (`native/` + `framework/`, com `loader.c` e headers). Esse código estava sob
licença de código aberto (GPL-3.0), **mas o autor não o distribuiu**: ele só existia
dentro de um port de terceiro (um zip de `20XX` que circulava entre ports), talvez
por acidente. O agente acabou compilando e usando esse código. O dono do kit
decidiu: **isso não se repete**.

## A regra

- **Código só vale se foi distribuído pelo autor ou pela fonte oficial**
  (repositório do autor, release oficial, site oficial, pacote oficial).
- **Código que só existe dentro de um port de terceiro NÃO conta como fonte
  legítima** — mesmo que tenha uma licença de código aberto no cabeçalho. A
  licença diz o que se pode fazer com o código *quando ele é distribuído*; ela
  não prova que o autor distribuiu aquela cópia.
- Encontrou um código assim? **Descarte-o: não use, não copie, não compile, não
  distribua, não coloque no pacote nem no repositório.** Apague a cópia local se
  ela só existe por esse caminho.
- Registre no relatório: o que era o código, onde ele apareceu, por que foi
  descartado, e o que foi feito no lugar dele.

## Teste rápido de decisão (aplique antes de usar qualquer código)

1. Quem publicou este código, e onde? (repo/release/site do autor = vale;
   "veio dentro do zip de um port" = não vale.)
2. O autor distribui esta versão, ou só uma versão diferente/mais antiga?
   (Só vale a versão que ele de fato distribui.)
3. Se a resposta for "não sei" ou "veio de um port": **descarte e crie do
   zero**. Não tente "limpar" o código copiado para parecer original.

## O que fazer no lugar: criar o motor/runtime do zero

Quando o runtime que falta só existe como código não distribuído, **o próprio
agente tenta criar o motor do zero**, a partir de:

1. **Documentação pública** — a base do kit (`port-knowledge/entries/`), as
   interfaces públicas (EGL/GLES, SDL2, ALSA, evdev, formatos NSO/NSP,
   especificações do motor do jogo quando públicas).
2. **Comportamento observado** — logs, `STOP` do runtime, chamadas de
   sistema/serviço que o jogo faz, erros que dizem o que falta.
3. **Interfaces que o jogo espera** — símbolos que o binário importa, serviços
   que ele chama, formatos de arquivo que ele lê (RomFS, `data.win`,
   `globalgamemanagers`, etc.).
4. **Runtimes que SÃO distribuídos pelos autores** — e podem ser usados
   normalmente: PortMaster e seus runtimes, `gmloader-next`, `portgen`
   (loaders `unity6-gles3`/`dtr-loader`), `pmunity`/`ua_host`, DroidPlay,
   `so_loader` escrito a partir da documentação do kit. Usar esses é
   diferente de copiar um código vazado: eles foram publicados pelos autores.

Escrever do zero não significa reinventar tudo de uma vez: comece pelo mínimo
que faz o jogo abrir (carregar o binário, resolver os símbolos, responder os
serviços mais simples, desenhar o primeiro quadro) e avance fase a fase, como
em "Loader, uma fase por vez". Se criar do zero for inviável no prazo, diga
isso com evidência — mas não volte a usar o código descartado como atalho.

## O que esta regra NÃO proíbe

- Usar os **templates do `portgen`** que já estão neste kit: eles são adaptações
  atribuídas ao projeto NextOS Ports, com texto de licença em
  `ferramentas/portgen/templates/unity/game/licenses/`. Se um dia a procedência
  de um template for posta em dúvida, aplique o teste acima a ele também.
- Ler código de terceiros **só por leitura**, para entender um comportamento
  (como já fazem as entradas `adaptadores-nextos-licoes.md` e
  `switch-opengl-runtime-nextos.md`). Ler não é copiar para o pacote.
- Usar o catálogo e os guias do projeto NextOs-Ports
  (`entries/fontes-publicas-ports.md`): catálogo, guias e ZIPs de compatibilidade
  são distribuídos pelo projeto. **Atenção:** a procedência do código-fonte do
  adaptador/runtime nesse projeto **não foi confirmada** nas páginas lidas —
  até confirmar onde o projeto publica o fonte do runtime, trate o código do
  adaptador como não confirmado e aplique esta regra.
