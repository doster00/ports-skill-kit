# Template de investigação e desenvolvimento de ports

Use esta pasta para iniciar um projeto Android, PC, emulação ou outro backend. O template prepara a área de trabalho. O layout que vai para o PortMaster depende da rota e será gerado ou validado separadamente.

No PowerShell, a partir de `<kit>`:

```powershell
python port-template/new-port.py '<ports>/meu-port'
```

O comando cria um diretório novo e grava no `CLAUDE.md` dele a referência à base compartilhada, às ferramentas de telemetria e à skill `/ports`. Se o destino já existir, escolha outro. Para adotar o fluxo num port existente, aproveite o `STATUS.md` e o modelo de experimento abaixo conforme necessário, preservando os arquivos atuais do projeto.

| Caminho do projeto criado | Para que serve |
|---|---|
| `AGENTS.md` | Instruções para qualquer agente (Codex, Claude…) e caminho absoluto do hub |
| `CLAUDE.md` | Só `@AGENTS.md`, para o Claude Code carregar o mesmo texto |
| `STATUS.md` | Estado atual, evidência mais recente e próximo teste |
| `experiments/` | Um registro por experimento que vale preservar |
| `src/` e `scripts/` | Código do port, build, launcher e diagnóstico próprios |
| `captures/` | Logs e telemetria bruta local, ignorados pelo Git |
| `gamedata/`, `build/`, `dist/` | Entradas privadas e saídas locais, ignoradas pelo Git |

Abra o Claude Code na pasta gerada e descreva o sintoma e como reproduzi-lo. O `CLAUDE.md` aponta para a skill central para leitura mesmo quando `/ports` não aparece no menu da sessão. Em `<kit>`, você também pode usar `/ports` e indicar o caminho do projeto.

**Como o conhecimento passa de um jogo para outro.** Atualize `STATUS.md` com o resultado específico do jogo. Se o experimento revelar uma assinatura que vale reconhecer ou um teste que serve a outros ports, registre a lição na [base central](../port-knowledge/README.md). Na próxima investigação, consulte o índice por sintoma, backend ou dispositivo. A base guarda a lição, as condições e a referência ao experimento. Logs grandes ficam na origem.

O primeiro teste de desempenho pode começar com `tools/handheld/README.md`. Use os diretórios e hashes registrados no experimento para comparar a mesma cena antes e depois. Se mover a base ou copiar um projeto para outro computador, ajuste `Base compartilhada` no `CLAUDE.md` gerado.
