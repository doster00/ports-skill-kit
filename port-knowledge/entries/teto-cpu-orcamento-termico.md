# Teto de CPU dá orçamento térmico à GPU (RK3562/RK3566, power_allocator)

Validado no Death's Door (APK Unity 2021, dtr-loader) no RG43H, 16/12/2026. Mesmo achado do Ninja Gaiden (T2) e do `gpu-cpucap` do dArkOS.

## Sintoma
- Jogo preso na GPU com q/s caindo depois de ~25 s; `cur_freq` da GPU pulando 900 → 500 → 300 MHz com o governor `performance`.
- **`min_freq` e `max_freq` da GPU mudam sozinhos durante o jogo (min = max)**: não é daemon, é o `power_allocator` do
  `soc-thermal` (trip passivo 75 °C) pondo limite pelo cooling device `thermal-devfreq-0`. Escrever `min_freq` não segura.
- A leitura de `load` do devfreq engana; amostre `cur_freq`, `scaling_cur_freq` e a temperatura a cada 5 s.

## Correção
Limitar `scaling_max_freq` da CPU só durante o jogo e restaurar no `trap EXIT` do launcher (ver
`<ports>/deathsdoor/portgen/Deaths Door/port/deathsdoor/launch.sh`, `DTR_CPU_MAX`). Death's Door, dentro do jogo:

| CPU máx. | GPU no jogo | q/s |
|---|---|---|
| 2016 (livre) | 300–500 | 9,8–12,8 |
| 1608 | 800–900 | 13,6–15,4 |
| 1416 | 800 | 13,2–13,3 |
| 1800 | 300–500 | 11,1–11,3 |

Ache o degrau por jogo: CPU baixa demais passa a segurar a thread de render (no título do DD, 1416 < 1608).
Compare sempre no mesmo estado térmico (rodadas seguidas a 78 °C dão ~1 q/s a menos).

## Medir dentro do jogo, não no título
O título/cutscene do Death's Door dava 18 q/s e o jogo 13–15; o teto de 1416 parecia pior só no título. Script com A injetado
pelo evdev (passa título, menu e diálogos) e capturas aos 60/90/120/150 s:
`<ports>/deathsdoor/scripts/ddgame.sh` + `scripts/inject.py` (do Pipistrello; ignora toques com o ES ativo).

## Lição lateral: varredura de índices do libmali
`perf record -g -t <UnityGfx>` mostrou 32 % da thread num laço NEON min/max do `libmali-bifrost-g52-g29p1.so` (+0x42d5b4):
o driver recalcula o intervalo de vértices de cada `glDrawElements` cujo index buffer foi reescrito por `glMapBufferRange`
(Unity: ~100 draws/quadro, ~516 KB). Sombra em RAM + `glDrawRangeElements` (`DTR_IBSHADOW=1` no adaptador do DD) tirou o laço
(−23 % de CPU na UnityGfx, título +5 %), mas **quebrou a HUD** (malhas de UI viraram lâminas) e não ganhou nada no jogo:
fica desligado. Sonda útil e segura: `DTR_IBPROF=1` (conta draws/índices por quadro, buffers reescritos e por qual via).
