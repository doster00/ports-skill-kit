# {{NAME}} — instruções para agentes

Hub da base: `{{WORKSPACE}}`. Se ainda não leu, leia `{{WORKSPACE}}/AGENTS.md` (regras e receitas).
Responda em português (pt-BR).

## O port
- Jogo / versão / loja:
- Engine e build (ex.: Unity 2019.4 Mono, GameMaker VM):
- Rota (ver `{{WORKSPACE}}/port-knowledge/ROUTES.md`):
- Console alvo:
- Onde estão os dados do jogo (nunca distribuir):

## Retomar
1. Leia `STATUS.md` (estado, evidência, próximo teste).
2. Sintoma conhecido? `{{WORKSPACE}}/port-knowledge/INDEX.md`.
3. Teste no console: `{{WORKSPACE}}/port-knowledge/TESTE-NO-CONSOLE.md`.

## Arquivos desta pasta
| Caminho | Conteúdo |
|---|---|
| `STATUS.md` | estado atual curto |
| `experiments/` | um registro por experimento relevante |
| `src/`, `scripts/` | código e scripts do port |
| `captures/`, `gamedata/`, `build/`, `dist/` | locais, fora do Git |

## Ao terminar
Antes de entregar: registre no `STATUS.md` se a apresentação gira em painel retrato (RG52 720x1280) e como o launcher
trata isso (`{{WORKSPACE}}/port-knowledge/entries/pacote-entrega-checklist.md`, item "Orientação do painel").

Atualize `STATUS.md`, a linha do port em `{{WORKSPACE}}/port-knowledge/PORTS.md` e, se a lição servir a outro jogo,
uma entrada em `{{WORKSPACE}}/port-knowledge/entries/`.
