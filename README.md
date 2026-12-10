# Kit de ports para consoles Linux ARM (skill + base + ferramentas)

Skill para agentes de código (Claude Code, Codex ou outro que leia `AGENTS.md`) que cria e diagnostica ports de jogos
Android, PC, Switch e GameMaker/Unity para consoles portáteis Linux ARM (R36S, RG43H, RG43V, RG52 Mini e afins, com
dArkOS/ArkOS e PortMaster). Junto vem a base de lições que a skill consulta e as ferramentas que ela manda usar.

Autor do kit: **doster00**. Licença: código GPL-3.0-or-later, textos CC BY-SA 4.0 ([LICENCAS.md](LICENCAS.md)). Ferramentas e projetos de terceiros citados aqui têm os autores listados em [CREDITOS.md](CREDITOS.md).

Gerado em 08/12/2026 a partir da base de trabalho do autor. Os caminhos foram trocados por relativos; `<ports>/<jogo>` indica a
pasta de um port do autor, que não vem no kit (as entradas da base explicam o que importa sem ela).

## Para quem é este kit

O usuário final **não é desenvolvedor**. É uma pessoa comum com um portátil que
quer jogar um jogo nele, sem esperar por desenvolvedores. O fluxo que o dono do
kit quer distribuir é: a pessoa instala o **Tailscale** no console e libera o
acesso para o agente; a partir daí, o agente gera o port e corrige pequenos
problemas de sistema sozinho, direto no console via SSH. A pessoa só fornece o
que só ela tem: o arquivo do jogo/APK, um PIN, uma confirmação na tela. As
receitas e regras deste kit são escritas para esse agente autónomo — ver
`AGENTS.md` e `port-knowledge/entries/orientacao-aos-agentes.md`.

## Fontes públicas que o kit usa (além das do autor)

| Fonte | Para quê |
|---|---|
| [PortMaster-New](https://github.com/PortsMaster/PortMaster-New) | padrão oficial de port (`port.json`, launcher `.sh`, `gptokeyb2`, teste em várias CFWs) |
| [RHH-Ports](https://github.com/JeodC/RHH-Ports) | ports Linux arm64 com campo de requisitos de capacidade no `port.json` (`opengl`, `power`, `!arkos`…) |
| [NextOs-Ports](https://github.com/NextOs-Ports/nextos-universal-ports) | catálogo de ports por plataforma de origem, guias por jogo (procedência do código do adaptador **não confirmada** — ver `entries/procedencia-codigo.md`) |
| [portmaster-unity](https://github.com/wild1walker/portmaster-unity) | player Unity no PortMaster (rotas `mono-arm64`, `il2cpp-arm64`, `apk`; armhf só na tag `last-armhf`) |
| [FAQ PortMaster](https://portmaster.games/contribute/) | como contribuir: portar, documentar, testar |

Detalhe em `port-knowledge/entries/fontes-publicas-ports.md`.

## O que vem

| Pasta | Conteúdo |
|---|---|
| `AGENTS.md` | roteador: as três receitas ("crie o port de X", "corrija X no port Y", "no firmware, preciso de Y") e as regras fixas |
| `skills/ports/` | a skill (`SKILL.md` + `references/performance.md`) |
| `port-knowledge/` | `INDEX.md` (sintoma → entrada), `ROUTES.md` (engine → rota), `DEVICES.md`, `TESTE-NO-CONSOLE.md`, `PORTS.md` (jogos já avaliados e vereditos), `entries/` (lições) |
| `port-template/` | `new-port.py`: cria a pasta de um port novo (`AGENTS.md`, `STATUS.md`, `experiments/`) |
| `tools/` | triagem de Switch e de recompilação, coleta no aparelho, Select+Start, resumo de quadros, capturas, memória Vulkan ([tools/README.md](tools/README.md)) |
| `apkport/` | analisa um APK, escolhe a rota, gera e testa o port ([apkport/README.md](apkport/README.md)) |
| `ferramentas/portgen`, `ferramentas/forceclose` | gerador de port Unity/GameMaker; fechar jogo travado com START+L3 |

Não vem: jogos, APKs, dados de jogo, chaves, imagens de firmware, binários de terceiros, guias de terceiros (só o índice em
`port-knowledge/ref/README.md`) e os ports do autor.

## Instalar

Requisitos: Python 3.10+ no PC; para compilar, WSL/Linux com clang ou gcc cruzado para aarch64/armhf; acesso SSH ao console.

```
python instalar.py            # Claude Code (~/.claude/skills/ports) e Codex (~/.codex/skills/ports), se existirem
python instalar.py --claude   # só um deles
python instalar.py --codex
```

O instalador copia `skills/ports` e escreve dentro dela o caminho absoluto deste kit (a skill lê a base daqui). Se mover o
kit de lugar, rode de novo. Outros agentes: aponte-os para `AGENTS.md` na raiz do kit.

## Usar

Peça em linguagem comum, de um dos três jeitos (o `AGENTS.md` traduz cada um numa receita):

- "Crie o port do jogo X" (diga onde está o jogo e o console). O agente identifica engine e build, procura o jogo em
  `PORTS.md`, escolhe a rota em `ROUTES.md`, cria a pasta com `port-template/new-port.py` e trabalha fase a fase.
- "Corrija o problema X do port Y". Procura o sintoma em `port-knowledge/INDEX.md` antes de testar.
- "No console X, preciso de Y" (firmware). Este kit cobre só jogos; para firmware use a documentação do seu sistema.

No Claude Code a skill também abre com `/ports <pedido>`.

Ferramentas soltas (sem agente):

```
python tools/switch/swpkg.py nso main --imports          # triagem de NSO
python tools/handheld/handheld.py --help                 # coleta no aparelho
python tools/device/framesum.py frames.txt 30 120        # quadros lentos do UA_FRAME_LOG
python tools/device/raw2png.py cap.rgb 640x480 rgb       # captura crua → PNG
python3 exitwatch.py "$GAMEDIR" meujogo.aarch64 &        # no launcher: Select+Start fecha
```

## Regras que o kit impõe ao agente

- Só jogo e dados fornecidos pelo usuário; nunca baixar jogo/APK nem distribuir dados de jogo, chaves ou credenciais.
- **Regra primária: fazer todo o esforço possível para o jogo rodar.** Não pare no primeiro bloqueio.
- A regra antiga de não contornar licença/DRM e tratar PairIP como algo a não remover **foi revogada pelo
  dono do kit em 10/12/2026** — não use essa regra para parar um port; analise o caminho técnico pelos
  méritos dele (ver `AGENTS.md`).
- **Procedência de código (regra do NextOS):** código que só existe dentro de um port de terceiro, sem ter
  sido distribuído pelo autor, é descartado — não use, não copie, não compile, não distribua. Nesse caso,
  tente criar o motor/runtime do zero.
- Sucesso só com evidência: captura de tela ou confirmação do usuário; processo vivo e áudio não provam imagem.
- Teste com limite de tempo próprio e restauração do EmulationStation garantida no console; meça o gargalo
  com números antes de trocar configuração, uma variável por vez.
- O console é do usuário: avisar antes de parar o EmulationStation, restaurar o que mudou.

## Manter a base

Ao resolver um problema que serve a outro jogo, o agente grava uma entrada em `port-knowledge/entries/` (modelo
`ENTRY.template.md`) e uma linha em `INDEX.md`. Regras em `port-knowledge/README.md`.
