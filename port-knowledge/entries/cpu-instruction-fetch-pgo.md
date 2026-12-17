# Slow recomp on A35/A53: instruction-fetch bottleneck, PGO helps

- Scope: NSMBW WiiCompiled (106 MB of code) on the R36S, Nov 2026.
- Recognize: CPU at 100% on one thread, micro-optimizations of hot functions "in the noise". `perf stat`: IPC 0.27, L1I 30 misses/thousand instructions.
- Test: `perf stat -e instructions,cycles,L1-icache-load-misses,l2d_cache_refill`. Low IPC + high L1I = code too large, not a specific function.
- Result: PGO (clang, profile from the user playing) 17.0 → 19.3 img/s (+13%), L1I 33.5 → 25.1/thousand. lld hot/cold layout and frameskip: no gain.
- Details: `__llvm_profile_write_file` is hidden → `pgodump.so` (LD_PRELOAD, SIGUSR1). Scripts in `<ports>/nsmbw-recomp/rg43h/vgx-tools/`, section 0.11 of `ESTADO-VGX.md`.
- **Wiicompiled runtime on AArch64 (NSMBW, Mario Kart Wii and derivatives):** `GuestFlat::RequiresCheckedAccess()`
  is a global (kernel page size) tested in every `FlatRead*/FlatWrite*`, with the slow path inline
  at each access. With a 4 KiB page kernel (`getconf PAGESIZE`), compile with `-DMKW_GUEST_FLAT_FIXED_PAGE_SIZE=1`
  and put a page check at the start: NSMBW 115 → 77 MB binary, code 87 → 49 MB, +2.8% on the title
  on the R36S (2026-11-29). IR-based PGO needs a new profile after this (the hash includes pre-inlining).
  To test a flag by compiling a single file: `clang -include cmake_pch.hxx` uses the `.pch` next to the `.hxx` by itself
  and ignores `-D`; copy the `.hxx` elsewhere. Details: `ESTADO-VGX.md` 0.13.
- Also worth knowing: logic tied to the frame leaves the game in slow motion (see `r36s-vgx-logic-frameskip.md`); frame interpolation enabled in the menu brought everything down.
