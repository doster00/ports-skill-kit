# Base compartilhada de ports

Consulte o [índice](INDEX.md) por sintoma, backend ou aparelho. Documentos fixos: [PORTS.md](PORTS.md) (catálogo — atualize a linha do port ao fim de cada trabalho), [ROUTES.md](ROUTES.md), [DEVICES.md](DEVICES.md), [TESTE-NO-CONSOLE.md](TESTE-NO-CONSOLE.md). Esta pasta fica no workspace comum, fora dos projetos individuais. Cada entrada precisa fazer sentido por si só se o port de origem estiver offline.

Ao encerrar um experimento, atualize o estado e a evidência no projeto. Publique na base se descobriu uma assinatura de erro, um teste discriminante, uma limitação de compatibilidade ou uma correção que pode se aplicar a outro port. Um teste negativo bem documentado também conta. Rotule hipóteses como tal e mantenha-as no projeto até ter evidência útil para compartilhar.

1. Busque entradas que tratam do mesmo sintoma ou mecanismo. Atualize a mais adequada quando houver sobreposição.
2. Use [ENTRY.template.md](ENTRY.template.md) para um caso novo. Registre evidência verificável, escopo e limitações. O que foi medido em uma combinação de driver e hardware pode mudar em outra.
3. Atualize `INDEX.md` com uma linha e coloque o caminho da entrada no experimento de origem. Use termos que vão aparecer na próxima busca, como módulo, engine, erro e sintoma.
4. Mantenha logs brutos e dados do jogo no projeto. Use referência local ou pública à evidência, sem credenciais, IPs privados ou assets nos documentos compartilhados. Se a base for mantida por mais de uma pessoa ou computador, versione esta pasta num repositório comum e sincronize por Git.

Uma descoberta comprovada vira referência. Quando o mesmo procedimento começa a se repetir entre ports, extraia-o para uma ferramenta comum. Atualize a skill só quando a descoberta muda a maneira de decidir ou de testar.
