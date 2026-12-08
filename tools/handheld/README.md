# Diagnóstico compartilhado para Claude Code

Python 3.8+, biblioteca padrão. `probe`, `collect` e `profile` rodam no Linux do aparelho; `report` e `compare` também rodam no Windows. `perf` é opcional. Nenhum comando conecta por SSH, inicia/encerra jogos, muda serviços, clocks, permissões ou sysctls. Diretórios de captura devem ser novos: não há sobrescrita automática.

## Primeiro uso

No Claude Code aberto em `<kit>`, invoque `/ports` ou `/darkos-aislpc` (reinicie a sessão se a instalação não aparecer). `CLAUDE.md` aponta para as duas skills. Em outro workspace elas não são globais; copie as skills **junto com** `tools/handheld` e ajuste as referências ao acervo, ou trabalhe a partir deste workspace.

Para uma tarefa nova, copie `STATUS.template.md` para `STATUS.md` do projeto e preencha somente dados confirmados. Não copie o histórico inteiro para o contexto. O pacote histórico `Claude-contexto` foi preservado.

## Coleta no aparelho

Copie `handheld.py` para uma pasta de trabalho do console usando seu acesso SSH já configurado. Não embuta senhas em comandos. Identifique o **PID real do jogo**, não o launcher ou `gptokeyb`, e execute no console:

```sh
python3 handheld.py probe > probe.json
python3 handheld.py collect --pid 1234 --seconds 45 --interval 1 \
  --scene "save A, combate inicial, 20s de aquecimento" \
  --config "backend X; 960x540; low; limite 30fps" --out captura-a
```

Troque 1234 pelo PID medido. O comando ocupa o terminal pela duração solicitada; rode uma vez e aguarde, sem polling frequente pelo modelo. Interromper com Ctrl+C finaliza o resumo e deixa o jogo intacto. Processo que termina/reutiliza PID encerra a coleta. Threads curtas podem escapar à amostragem. Só o PID escolhido é medido, não seus filhos; jogos multiprocesso precisam de capturas separadas.

Arquivos:
- `metadata.json`: dispositivo, cena/configuração, identidade e SHA256 do executável.
- `samples.jsonl`: amostras completas; não carregar tudo na conversa.
- `summary.json`: CPU por TID, memória, sensores, I/O, falhas e limitações.

Leia `summary.json` primeiro. CPU média do processo usa deltas de CPU/tempo monotônico; 100% equivale a um núcleo, não ao SoC inteiro. O ranking por thread usa tempo de CPU observado; não soma necessariamente ao processo. I/O negado e sensores ausentes não viram zero. Temperaturas são por zona com seu nome, sem assumir que toda zona é CPU. Frequências são as reportadas pelo sysfs e não provam clock efetivo ou throttling.

## Localizar funções

```sh
python3 handheld.py profile --pid 1234 --seconds 20 --out perfil-a
# Depois, se houver suporte de unwind e simbolos apropriados:
python3 handheld.py profile --pid 1234 --tid 1235 --seconds 20 \
  --call-graph dwarf --out perfil-thread
perf report --stdio --no-children -i perfil-a/perf.data > perfil-a/report.txt
```

O padrão é evento software `cpu-clock`, 49 Hz, sem pilhas: uma captura inicial modesta de IPs. `--event cycles` exige evento disponível. `--call-graph fp` depende de frame pointers; `dwarf` exige suporte e gera mais dados. Analise `perf.log` para perdas/erros; código de saída zero sozinho não prova perfil útil. `profile` preserva mapas, comando e identificação do alvo, sem copiar dados do jogo. O `perf` pode estar ausente, ser um wrapper sem binário para o kernel ou não ter permissão. Nesse caso a falha é explícita; o script não usa sudo nem muda `perf_event_paranoid`.

`perf.data` requer ferramentas/símbolos compatíveis para análise. Bibliotecas Android mapeadas por loaders próprios e JIT podem não simbolizar automaticamente. Guarde build-id/símbolos correspondentes separadamente. Duração com thread dormindo não aparece como amostras on-CPU; investigue espera com instrumentação ou captura específica de escalonamento.

## Frames e comparação

Este coletor **não mede frames/GPU automaticamente**. Um loader instrumentado pode gerar CSV com a coluna `frame_ms` (intervalo positivo em milissegundos). Registre se o intervalo mede loop, submissão ou apresentação; esses pontos não são equivalentes. Exemplo de arquivo de entrada:

```csv
frame_ms
33.3
34.1
```

No console ou PC:

```sh
python handheld.py report captura-a --frames frames.csv --out captura-a/summary-frames.json
python handheld.py compare captura-a/summary-frames.json captura-b/summary-frames.json
```

Sem frames, `compare captura-a captura-b` compara CPU e duração. O comando não declara melhoria automaticamente. Mudanças de firmware, cena, configuração ou hash geram avisos. Mesmo sem avisos, o usuário precisa garantir a mesma unidade física, cena e condições. Compare p95/p99 de frame time, repita execuções e confira visual/áudio/controle. Compare também coleta ligada/desligada para estimar overhead. Capture aquecimento separadamente; não misture startup e combate.

## Uso eficiente pelo Claude

1. Ler STATUS + skill aplicável; selecionar cena/critério de sucesso.
2. Coletar uma referência e ler o resumo.
3. Se CPU aponta thread quente, capturar perfil dessa thread; se há espera, escolher outra instrumentação.
4. Declarar hipótese e resultado esperado, alterar uma variável e repetir.
5. Atualizar STATUS com evidência e próximo teste. Não reler logs completos nem repetir hipóteses descartadas sem motivo.

Perfis, mapas, nomes de processos e caminhos podem revelar dados locais. Mantenha as capturas no projeto e revise antes de publicar. Não inclua arquivos de jogo no pacote de diagnóstico.

## Validação e limites

Execute `python -m unittest discover -s tools/handheld/tests -v` na raiz do workspace. O teste de integração de `/proc` roda apenas em Linux. Testes locais/WSL não comprovam compatibilidade com ARM, sensores Mali, qualidade visual, permissões perf ou overhead no console. Esses itens exigem teste em RG52 Mini/RG43H/RG43V.

Validação inicial em 28/11/2026: 11 testes passaram no WSL x86_64, incluindo captura real de um processo de teste e leitura offline do relatório. No Windows passaram 8 testes, com 3 exclusivos de Linux pulados. As duas skills passaram na validação estrutural. `perf` está ausente no WSL: ausência e falha simulada foram testadas, mas captura real de funções ainda não. Nenhum console foi acessado nesta instalação.

Hooks automáticos não foram instalados: nesta primeira versão a coleta é explícita para evitar overhead inesperado em cada edição. Instrumentação interna dos loaders e contadores GPU dependem do backend/driver real e são próximas etapas por projeto.
