# Host NVN→GLES (T2/NextOS): condvar global acorda todas as threads a cada SVC

**Visto em:** Pipistrello (Switch, Unity 2022.3 IL2CPP, RG43H), 14/12/2026. Vale para todo host derivado do
`native-bc` (Battle Chasers, Momodora, Terminator 2D, Animal Well, Infernax T2…): conferir se o fim do despacho de SVC
ainda faz `pthread_cond_broadcast(&kernel_changed)`.

## Sintoma
- Jogo 2D leve preso em ~8 q/s; reduzir a resolução quase não muda o fps (o swap cai, o replay sobe).
- `perf stat -e context-switches -p <pid>`: dezenas de milhares por segundo (Pipistrello: ~81 mil/s).
- `top`/`vmstat`: CPU de sistema 30–45%; `perf report --sort dso`: ~metade do processo em `[kernel]`
  (`arch_local_irq_restore`, `futex_wake`, `__schedule`).
- Por thread (`/proc/<pid>/task/*/status`, `voluntary_ctxt_switches`): muitas threads com a mesma taxa (~4.400/s) = manada.

## Causa
Todas as esperas do guest (ArbitrateLock/mutex, WaitProcessWideKey/condvar, WaitForAddress, WaitSynchronization)
dormiam no condvar global `kernel_changed`, e o handler do SIGTRAP terminava **toda** SVC/IPC com broadcast nele.
Com Unity (dezenas de workers do job system), cada chamada de sistema acordava todas as threads para nada.

## Correção (Pipistrello, `native-pipi/threading.h`, `zero_address_arbiter.h`)
- Um `pthread_cond_t` por thread do guest (`guest_cond(i)`); `kernel_wait` e `mutex_wait` esperam nele.
- Acordar o alvo: `mutex_release` → `next`; `key_signal` → threads marcadas `key_ready`; `zero_address_signal` → `selected`.
- Todos os `pthread_cond_broadcast(&kernel_changed)` → `kernel_broadcast()` = broadcast antigo (esperas do host continuam
  em `kernel_changed`) + acorda só quem está em WaitSynchronization (eventos têm sinalizadores demais para mapear).
- Chave de reversão: `PIPI_THREAD_WAKE=0`.

## Resultado
Mesmo binário, mesma resolução (640x360), GPU presa em 300–500 MHz pelo térmico: jardim **8,4 → 14,75 q/s**,
carregamento várias vezes mais rápido, CPU de sistema 37% → 16%, trocas 81 mil → 55 mil/s.

## 2.º passo: acordar por handle (14/12/2026 noite, binário `97cda914`)
`wait_synchronization` publica a lista de handles que espera (`guest_wait_list/count`); `kernel_broadcast` só acorda
quem tem algum pronto (evento com `initialized`, thread com state 3, `cancel`, ou handle inválido → acorda e deixa o laço
decidir). Checagem sem `stop()` (cópia de `session_slot`). Semântica igual; 99,4% dos acordares eram inúteis
(`PIPI_WAKE broadcasts/sent/skipped` no log). Reversão: `PIPI_HANDLE_WAKE=0`.
A/B no mesmo binário, 81–83 °C, GPU 300 MHz, jardim parado (4 corridas): **15,2/16,0 → 20,2/20,1 q/s**,
trocas 88 mil → 33,6 mil/s, CPU de sistema 50% → 23% de um núcleo.

## Lição de método
Antes de culpar shader/fill/térmico, rode `perf stat -e context-switches` e `perf report --sort dso` no processo:
custam 10 s e mostram se o CPU está no jogo, no host, no driver ou no kernel.
