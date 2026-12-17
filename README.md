# Kit de ports para consoles Linux ARM (skill + base + ferramentas)

Skill para agentes de código (Claude Code, Codex ou outro que leia `AGENTS.md`) que cria e diagnostica ports de jogos
Android, PC, Switch e GameMaker/Unity para consoles portáteis Linux ARM (R36S, RG43H, RG43V, RG52 Mini e afins, com
dArkOS/ArkOS e PortMaster). Junto vem a base de lições que a skill consulta e as ferramentas que ela manda usar.

Autor do kit: **doster00**. Licença: código GPL-3.0-or-later, textos CC BY-SA 4.0 ([LICENCAS.md](LICENCAS.md)). Ferramentas e projetos de terceiros citados aqui têm os autores listados em [CREDITOS.md](CREDITOS.md).

Gerado em 16/12/2026 a partir da base de trabalho do autor. Os caminhos foram trocados por relativos; `<ports>/<jogo>` indica a
pasta de um port do autor, que não vem no kit (as entradas da base explicam o que importa sem ela).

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

- Só jogo e dados fornecidos pelo usuário; nunca baixar jogo/APK nem distribuir dados de jogo.
- Não contornar DRM, licença ou ativação online.
- Sucesso só com evidência: captura de tela ou confirmação do usuário; processo vivo e áudio não provam imagem.
- O console é do usuário: avisar antes de parar o EmulationStation, restaurar o que mudou.

## Manter a base

Ao resolver um problema que serve a outro jogo, o agente grava uma entrada em `port-knowledge/entries/` (modelo
`ENTRY.template.md`) e uma linha em `INDEX.md`. Regras em `port-knowledge/README.md`.
