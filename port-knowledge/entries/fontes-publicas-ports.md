# Fontes públicas de ports (além do kit)

Levantamento de 10/12/2026. Use estas fontes a partir dos projetos oficiais;
para código de runtime, aplique sempre a regra de procedência
(`entries/procedencia-codigo.md`).

## PortMaster-New — https://github.com/PortsMaster/PortMaster-New

Repositório oficial do PortMaster, público, MIT, 1.500+ ports, um por pasta em
`ports/`, com `runtimes/` e `tools/`.

- Padrão oficial de port: `port.json`, `README.md`, `gameinfo.xml`, screenshot
  640x480, launcher `.sh` capitalizado, pasta do port com `licenses/` (um arquivo
  por componente), sem symlinks, `gptokeyb2` com `.ini` para mapeamento de controle.
- Ferramentas: `tools/pmsetup.sh` (clona só a pasta do port + `tools/` +
  `releases/`), `tools/build_release.py --quick-build <port>` (gera o zip de
  teste em `releases/`), `tools/build_data.py` (divide arquivos > 90 MB em
  partes de 50 MB).
- Regras de contribuição (`CONTRIBUTING.md`): só distribuir o que pode ser
  redistribuído; dados comerciais de jogo nunca vão no pacote — o jogador copia
  os seus; nomear exatamente uma fonte legítima em `port.json`/README;
  basear-se num port recente mesclado do mesmo tipo, não num template genérico;
  teste documentado obrigatório, em várias CFWs (AmberELEC, dArkOS, muOS,
  ROCKNIX, Knulli), com 640x480 obrigatório; assistente de IA deve ler o
  `AGENTS.md` do repo antes de escrever, e o autor é responsável por cada linha
  enviada.

## RHH-Ports — https://github.com/JeodC/RHH-Ports

Coleção pessoal pública, MIT (só os wrappers; assets e ferramentas de terceiros
mantêm as próprias licenças), ports para Linux arm64 que exigem o PortMaster
Framework.

- O campo de requisitos de capacidade no `port.json` — `hires`, `!lowres`,
  `power`, `opengl`, `vulkan`, `wide`, `analog_#`, `!arkos` (não roda em ArkOS
  por glibc antiga) — o agente deve ler **antes** de prometer que um port roda
  num console.
- Runtimes como squashfs em `runtimes/`, a instalar em `PortMaster/libs` no
  aparelho; instalação via site frontend, Pharos, ou adicionando
  `010_rhh.source.json` em `PortMaster/config/`; usar a branch BETA do app
  PortMaster para ter as ferramentas mais novas; pasta `unreleased/` mostra
  ports em andamento; problemas devem ser abertos como issue no próprio repo,
  não na comunidade PortMaster.

## NextOs-Ports — https://github.com/NextOs-Ports/nextos-universal-ports

Catálogo oficial NextOS Ports, público, criado em 14/09/2026, modelo BYO-data
(dados da própria cópia do jogador).

- Catálogo por plataforma de origem (`ports-android`, `ports-ios`,
  `ports-vita`, `ports-ps2`, `ports-gamecube`, `ports-wii`, `ports-switch`,
  `ports-pc`, `ports-web`), ZIPs de compatibilidade nas Releases com SHA-256
  quando disponível, `NXExtract` para preparar os dados locais, catálogo JSON
  para integração, guia por jogo com requisitos e aparelhos verificados, e
  suporte no Discord `#port-help` (informar jogo, versão do port, aparelho,
  firmware e log).
- **Procedência do código do adaptador/runtime: NÃO CONFIRMADA.** O que as
  páginas lidas mostram: o repo distribui catálogo, guias e ZIPs de ports;
  `tools/` é só extração/instalação BYO-data; `ports-switch/` está marcado como
  "em breve / coming soon", sem conteúdo. Não foi encontrado, nas páginas
  lidas, o código-fonte do adaptador NextOS (`native/`/`framework/`,
  `loader.c` e headers) publicado por este projeto, nem um link para o
  repositório de origem desse runtime. O que falta verificar: onde o projeto
  publica o código-fonte do runtime (repo, release com fonte, ou documento de
  procedência), se os ZIPs das Releases incluem fonte/licença do runtime, e se
  há uma declaração do autor de que ele distribui aquela versão. **Até lá, o
  código do adaptador continua sob a regra de descarte**, e o agente deve criar
  o runtime do zero a partir de documentação pública e comportamento observado.

## portmaster-unity — https://github.com/wild1walker/portmaster-unity

Ferramenta do autor para Unity no PortMaster, pública: roda o player Android
do Unity nativamente no Linux ARM, sem Android/emulador/x86; nenhum arquivo do
Unity ou do jogo está no repo — o jogador traz a própria cópia, e o player vem
no `donor/` do port.

- Rotas atualizadas: `mono-arm64`, `il2cpp-arm64`, `apk`, `box64`; só aarch64
  (a rota armhf 32 bits foi removida em 28/11/2026, tag `last-armhf`); primeira
  execução faz a conversão no aparelho (`patchlog.txt`/`log.txt`).
- Resultados medidos: Cuphead 55–60 fps; Hollow Knight em Unity 6000, 32–34 fps
  com 1 GB apertado.
- Avisos medidos: texturas BC/DXT crescem muito em RAM e devem ser convertidas
  para ASTC; som FMOD silencioso sem a lib ARM da versão do jogo; Wwise via
  `wwplay`; modo ponteiro e teclado na tela para menus/mouse — D-pad move, A
  digita, B apaga, X espaço, Y shift, Start confirma, Select cancela.
- Compatibilidade por versão em `docs/compat/games.md`.

## FAQ PortMaster — https://portmaster.games/contribute/

Formas de contribuir: portar jogos (Love2D, GameMaker e outros), melhorar a GUI
(temas, traduções), escrever documentação, ajudar no Discord; começar pequeno
(corrigir um erro, testar um port), ler os guias de motor e de empacotamento
antes de portar, e pedir ajuda no Discord antes de começar algo duvidoso.
