# Desempenho: localizar antes de corrigir

Use `tools/handheld/handheld.py` e o README correspondente, compartilhados com a skill dArkOS.

## Ciclo

1. Escolha cena/save/ação repetível, aquecimento e duração. Registre resolução, limite de FPS, qualidade, backend e versões. Não compare menu com combate.
2. `probe` no aparelho detecta arquivos/recursos disponíveis; presença de perf não garante permissão ou PMU funcional.
3. `collect` por 30–60 segundos fornece CPU por TID, frequência/temperatura, memória, falhas de página e I/O. Comece em 1 Hz. O coletor não inicia nem encerra o jogo.
4. Abra `summary.json`; se uma thread concentra CPU, use `profile` no PID ou TID relevante. Amostras de CPU não mostram diretamente onde uma thread dormiu.
5. Preserve `perf.data`, mapas e binário correspondente para simbolização. Sem símbolos, reporte biblioteca/endereço; não invente função. Código gerado/JIT e bibliotecas carregadas por loaders próprios podem exigir mapas/símbolos adicionais.
6. Se a suspeita for espera, escolha uma captura curta de escalonamento ou instrumentação de bloqueios. `strace`/ftrace podem perturbar o processo; use filtros e duração limitada, não tracing global contínuo.
7. Faça alteração isolada, repita a cena e `compare`. Confirme visual/áudio/controle; compare coleta ligada/desligada e repita execuções para distinguir ruído de ganho.

## Leitura correta

- CPU usa escala 100% = um núcleo lógico ocupado. O processo pode passar de 100%; uma thread pode migrar de núcleo. Uma thread a 88% não prova serialização como causa nem necessidade de paralelizar.
- Perfil amostrado mostra participação nas amostras, não tempo exato de cada chamada. Custos inclusivos de pilhas se sobrepõem; não some como exclusivos.
- Frequência baixa + temperatura alta é indício, não prova isolada de throttling. Leia também limites/governor e eventos disponíveis.
- FPS de apresentação não prova imagem nem trabalho útil. Meça intervalos no ponto explicitamente identificado. O importador aceita `frame_ms` de instrumentação externa, não fabrica FPS a partir de CPU.
- Ausência de métricas GPU ou frames é `null`/limitação. Não concluir CPU-bound só porque não há contador GPU.
- Redução de resolução pode ajudar a discriminar custos, mas também altera trabalho de CPU; sozinha não demonstra gargalo GPU.

## Métodos já validados nos ports (dez/2026)

- **Teto primeiro:** descubra se o limite é thread do jogo, thread de render, GPU ou apresentação (1 pixel por draw, ABBA,
  frequência fixa). Taxa presa num degrau (20/30) costuma ser apresentação/vblank, não trabalho. `port-knowledge/entries/achar-o-teto-e-medir.md`.
- **Quadro a quadro em Unity (ua_host):** `UA_FRAME_LOG` + `tools/device/framesum.py frames.txt <de> <ate> [alvo_ms]` classifica
  cada quadro lento em GC, swap, falta de página, leitura ou nada, com temperatura e relógios na janela.
- **GPU por draw:** glFinish por draw só em build diagnóstico (ex.: `GB_FBO_STATS=3`); o custo costuma estar em 1–3 shaders.
  `port-knowledge/entries/gpu-por-draw-shaders-do-jogo.md`.
- **Relógios e calor (RK3326):** `port_clocks.py` (terceiros, zip do Infernax) fixa DDR 666/GPU 520 com recuo a 82 °C. Compare
  execuções só com temperatura parecida; registre `thermal_zone*` antes e depois. Ganho que some na segunda rodada é calor.
- **Memória:** RSS + swap no pico; GPU Mali em `/sys/kernel/debug/mali0/gpu_memory` (aparece como file-rss);
  Vulkan por objeto com `tools/gpu/vkmemlog/` (via `LD_LIBRARY_PATH`, não `LD_PRELOAD`).
- **Espera sem CPU:** uprobes (`perf probe`) em IL2CPP/nativo mostram onde o jogo está parado; não serve para `.so` mapeado rwx
  por loader próprio (use gdb). `port-knowledge/entries/il2cpp-uprobes-perf.md`.

## Instrumentação dos nossos loaders

Build otimizado com símbolos separados; preserve build-id e símbolos da versão executada. Considere `-g -fno-omit-frame-pointer` em build diagnóstico, verificando efeito no desempenho. `fp` depende de frame pointers; `dwarf` depende de suporte de unwinding e aumenta volume/overhead. Não recompile o jogo fechado por suposição.

Adicione contadores/tempos monotônicos opcionais para uploads/conversões de textura, compilação de shaders, tradução de API, áudio e espera de apresentação. Agregue periodicamente; não faça log a cada chamada quente. Evite flush/sincronização GPU só para medir CPU: tempo de submissão não é duração GPU. Desligue instrumentação por padrão.

Fontes técnicas: https://www.kernel.org/doc/html/latest/admin-guide/perf-security.html e https://github.com/torvalds/linux/blob/master/tools/perf/Documentation/perf-record.txt . Consulte detalhes atuais apenas quando necessários.

## Térmico e teto de CPU (16/12/2026)

- Amostre `cur_freq` da GPU, `scaling_cur_freq` da CPU e a temperatura a cada 5 s; o `load` do devfreq engana.
- `min_freq = max_freq` mudando sozinho na GPU = `power_allocator` (trip 75 °C), não daemon. Teto de CPU no launcher, restaurado
  no `trap EXIT`, rende mais q/s que o clock máximo: Death's Door 1608 MHz → 13,6–15,4 q/s; Ninja Gaiden CPU 1416 + GPU 700 = 20,3.
  Entrada: `port-knowledge/entries/teto-cpu-orcamento-termico.md`.
- Antes de concluir "não depende de pixel", confira o viewport real (`port-knowledge/entries/apk-unity-escala-de-render.md`).
