# Load hitches in Unity Mono: measuring JIT properly and jitwarm's `.cctor` probe

- Scope: ua_host (pmunity) with Unity 2020.3.21f1 armeabi-v7a Mono (`libmonobdwgc-2.0.so`), measured on Olija on the R36S
  on 2026-12-06. The measurement rule applies to any Mono port on ua_host. The probe applies only to this lib build
  (checked byte by byte); for another build step 3 must be redone.

## 1. Do not conclude "it's JIT" from the sampler
- `UA_HITCH_TRACE` samples UnityMain by signal. In a global stop (Boehm GC, which stops all threads) almost no
  samples come out, and "no answer" indicates a thread stuck in the kernel. So the few samples that do come out exaggerate what
  shows up in them (JIT).
- Use `UA_JIT_LOG=1`: it writes `[jit] N methods, X ms of a Y ms frame at T s` for each long frame. Cross it with `[hitch]`
  using `<ports>/olija/scripts/jitsum.py <log.txt>`.
  Olija: the 8–10 s scene-change hitches had 2–250 ms of JIT; only the 1st load had ~2.3 s.
- An isolated "compilation" of 1–3 s that lands on a different method every run is not compile cost. It is a stop
  (GC or page) that happens inside it.

## 2. When jitwarm leaves many methods out
- Log: `static constructors: no probe for this runtime` + `N waiting for their classes' static constructors`.
  Without a probe for the runtime, no method that touches a class with a `.cctor` is compiled ahead of time. The original ua_host only has a
  probe for the Mono 2.6 of Unity 2017.4 armv7.
- Do not turn on `UA_JIT_WARM_DEFER=0` to "fix" it: it runs the `.cctor`s on frame 60, out of the game's order.

## 3. How to write the probe for another Mono build
1. Disassemble `mono_runtime_class_init_full` (capstone on Windows: `pip` already installed; do not name the script `dis.py`).
   The first test is `if (vtable->initialized) return TRUE`. On 2020.3 armv7: `ldrsb r0,[r0,#0x19]` → byte 0x19
   (on 2017.4 it was bit 1 of byte 0x1b).
2. In `runtime/host/jitwarm.c`: `ran_X(klass)` reads the byte at `jitwarm_class_vtable(jitwarm_domain_get(), klass)`;
   `probe_X(h)` checks the symbol address and an FNV-1a of the first bytes up to the `beq`. Install it in `install()`
   with `jitwarm_set_probe(ran_X, JITWARM_CALL_CCTORS)`.
3. Mono 6 (Unity 2019+): the inliner runs the `.cctor` of a `beforefieldinit` class from **any** small inlined callee
   (IL ≤ 20 bytes or AggressiveInlining), not only AggressiveInlining, as long as the vtable already exists. The probe itself creates
   vtables. The `JITWARM_CALL_CCTORS` flag checks the callee's class and walks its body (up to depth 10).
4. Prove it with `UA_JIT_WARM_CHECK=1`, which now also works on Mono 6 (`method_begin_invoke`): it must give
   `0 static constructors ran inside them`.
- Ready implementation (local, uncommitted): `~/gk/portmaster-unity/runtime/host/jitwarm.{c,h}` in WSL (originals
  `*.before-olija-probe`); `UA_JIT_WARM_PROBE=0` turns it off. `test_jitwarm` passes (19 cases).
- Gain on Olija: methods waiting 1826 → ~225, 1st-load JIT 2.3 → 1.6 s. `UA_JIT_WARM_THREAD=1` gave no further gain.
