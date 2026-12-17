# NVN→GLES host (T2/NextOS): a global condvar wakes every thread on each SVC

**Seen in:** Pipistrello (Switch, Unity 2022.3 IL2CPP, RG43H), 2026-12-14. Applies to every host derived from
`native-bc` (Battle Chasers, Momodora, Terminator 2D, Animal Well, Infernax T2…): check whether the end of the SVC dispatch
still does `pthread_cond_broadcast(&kernel_changed)`.

## Symptom
- A light 2D game stuck at ~8 steps/s; lowering the resolution barely changes fps (swap drops, replay rises).
- `perf stat -e context-switches -p <pid>`: tens of thousands per second (Pipistrello: ~81 thousand/s).
- `top`/`vmstat`: system CPU 30-45%; `perf report --sort dso`: about half of the process in `[kernel]`
  (`arch_local_irq_restore`, `futex_wake`, `__schedule`).
- Per thread (`/proc/<pid>/task/*/status`, `voluntary_ctxt_switches`): many threads with the same rate (~4,400/s) = herd.

## Cause
All guest waits (ArbitrateLock/mutex, WaitProcessWideKey/condvar, WaitForAddress, WaitSynchronization)
slept on the global condvar `kernel_changed`, and the SIGTRAP handler ended **every** SVC/IPC with a broadcast on it.
With Unity (dozens of job-system workers), every system call woke all threads for nothing.

## Fix (Pipistrello, `native-pipi/threading.h`, `zero_address_arbiter.h`)
- One `pthread_cond_t` per guest thread (`guest_cond(i)`); `kernel_wait` and `mutex_wait` wait on it.
- Wake the target: `mutex_release` → `next`; `key_signal` → threads marked `key_ready`; `zero_address_signal` → `selected`.
- Every `pthread_cond_broadcast(&kernel_changed)` → `kernel_broadcast()` = the old broadcast (host waits stay
  on `kernel_changed`) + wakes only those in WaitSynchronization (events have too many signalers to map).
- Revert switch: `PIPI_THREAD_WAKE=0`.

## Result
Same binary, same resolution (640x360), GPU pinned at 300-500 MHz by thermals: garden **8.4 → 14.75 steps/s**,
loading several times faster, system CPU 37% → 16%, switches 81 thousand → 55 thousand/s.

## 2nd step: wake by handle (2026-12-14 night, binary `97cda914`)
`wait_synchronization` publishes the list of handles it waits on (`guest_wait_list/count`); `kernel_broadcast` only wakes
those with one ready (event with `initialized`, thread with state 3, `cancel`, or invalid handle → wake and let the loop
decide). The check runs without `stop()` (copy of `session_slot`). Same semantics; 99.4% of the wakeups were useless
(`PIPI_WAKE broadcasts/sent/skipped` in the log). Revert: `PIPI_HANDLE_WAKE=0`.
A/B on the same binary, 81-83 °C, GPU 300 MHz, idle garden (4 runs): **15.2/16.0 → 20.2/20.1 steps/s**,
switches 88 thousand → 33.6 thousand/s, system CPU 50% → 23% of one core.

## Method lesson
Before blaming shader/fill/thermals, run `perf stat -e context-switches` and `perf report --sort dso` on the process:
they take 10 s and show whether the CPU is in the game, the host, the driver or the kernel.
