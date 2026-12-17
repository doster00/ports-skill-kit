# Medir o pico de RSS sem GNU time no console

- No RG43H com dArkOS, o teste ARM64 do Witcher 2 tinha `python3` e `timeout`, mas o console não tinha `/usr/bin/time`.
- Execute `timeout` com `subprocess.run` e, depois que ele sair, leia `resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss`. No Linux a medida vem em KiB. O script também registra o código de saída e coleta `free -k` antes e depois.
- Use um processo Python novo para cada rodada. A métrica dá o maior RSS individual na árvore de filhos aguardados. Para medir memória agregada, GPU ou a menor folga do sistema durante a execução, use amostragem específica.
- Script para copiar: `<ports>/witcher2/scripts/boot-rg43h.sh`. Evidência: `<ports>/witcher2/experiments/2026-12-10-rg43h-headless.md`.
