# Travadas de carga no Unity Mono: medir o JIT direito e o probe de `.cctor` do jitwarm

- Escopo: ua_host (pmunity) com Mono do Unity 2020.3.21f1 armeabi-v7a (`libmonobdwgc-2.0.so`), medido no Olija no R36S
  em 06/12/2026. A regra de medição vale para qualquer port Mono no ua_host. O probe vale só para essa build da lib
  (conferida byte a byte); para outra build é preciso refazer o passo 3.

## 1. Não concluir "é JIT" pelo amostrador
- O `UA_HITCH_TRACE` amostra a UnityMain por sinal. Numa parada global (GC do Boehm, que para todas as threads) quase
  não sai amostra, e "no answer" indica thread presa no kernel. Por isso as poucas amostras que saem exageram o que
  aparece nelas (JIT).
- Use `UA_JIT_LOG=1`: ele escreve `[jit] N methods, X ms of a Y ms frame at T s` para cada quadro longo. Cruze com `[hitch]`
  usando `<ports>/olija/scripts/jitsum.py <log.txt>`.
  Olija: as travadas de troca de cena de 8–10 s tinham 2–250 ms de JIT; só a 1ª carga tinha ~2,3 s.
- Uma "compilação" isolada de 1–3 s que cai num método diferente a cada execução não é custo de compilar. É uma parada
  (GC ou página) que acontece dentro dela.

## 2. Quando o jitwarm deixa muitos métodos de fora
- Log: `static constructors: no probe for this runtime` + `N waiting for their classes' static constructors`.
  Sem probe para o runtime, nenhum método que toca classe com `.cctor` é compilado antes. O ua_host original só tem
  probe para o Mono 2.6 do Unity 2017.4 armv7.
- Não ligue `UA_JIT_WARM_DEFER=0` para "resolver": ele roda os `.cctor` no quadro 60, fora da ordem do jogo.

## 3. Como escrever o probe para outra build de Mono
1. Desmonte `mono_runtime_class_init_full` (capstone no Windows: `pip` já instalado; não chame o script de `dis.py`).
   O primeiro teste é `if (vtable->initialized) return TRUE`. No 2020.3 armv7: `ldrsb r0,[r0,#0x19]` → byte 0x19
   (no 2017.4 era o bit 1 do byte 0x1b).
2. Em `runtime/host/jitwarm.c`: `ran_X(klass)` lê o byte em `jitwarm_class_vtable(jitwarm_domain_get(), klass)`;
   `probe_X(h)` confere o endereço do símbolo e um FNV-1a dos primeiros bytes até o `beq`. Instale-o em `install()`
   com `jitwarm_set_probe(ran_X, JITWARM_CALL_CCTORS)`.
3. Mono 6 (Unity 2019+): o inliner roda o `.cctor` de classe `beforefieldinit` de **qualquer** callee pequeno inline
   (IL ≤ 20 bytes ou AggressiveInlining), não só AggressiveInlining, desde que a vtable já exista. O próprio probe cria
   vtables. A flag `JITWARM_CALL_CCTORS` confere a classe do callee e percorre o corpo dele (até profundidade 10).
4. Prove com `UA_JIT_WARM_CHECK=1`, que agora também funciona no Mono 6 (`method_begin_invoke`): precisa dar
   `0 static constructors ran inside them`.
- Implementação pronta (local, sem commit): `~/gk/portmaster-unity/runtime/host/jitwarm.{c,h}` no WSL (originais
  `*.before-olija-probe`); `UA_JIT_WARM_PROBE=0` desliga. `test_jitwarm` passa (19 casos).
- Ganho no Olija: métodos na espera 1826 → ~225, JIT da 1ª carga 2,3 → 1,6 s. `UA_JIT_WARM_THREAD=1` não deu ganho a mais.
