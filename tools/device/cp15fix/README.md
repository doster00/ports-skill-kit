# cp15fix.so — CP15 barrier SIGILL on an arm64 kernel without emulation

arm64 kernels built without `CONFIG_ARMV8_DEPRECATED` (Arch-R 3.2.0, RK3562, kernel 7.3.7) raise **SIGILL** in
32-bit programs that use the old ARMv6 instructions: the barrier `mcr p15,0,Rt,c7,c10,5` (and c7,c10,4 / c7,c5,4),
`SWP` and `SETEND`. Clear sign: `/proc/sys/abi/cp15_barrier` is missing. dArkOS (Rockchip kernel) emulates them, which is why the same
port works there.

`cp15fix.so` (armhf, `LD_PRELOAD` only in the 32-bit process) installs a SIGILL handler ahead of all others, intercepts
the program's `sigaction`/`signal` for SIGILL so it stays in front (the program's handler becomes the "next" one), replaces the barrier with the
equivalent ARMv7 one (`dmb ish`/`dsb ish`/`isb`) in the code itself (ARM and Thumb) and continues. Any other instruction is
logged (`[cp15fix] unhandled SIGILL at ...`) and passed on to the program's handler. It does not emulate SWP/SETEND.

Use in the launcher (only where there is no emulation, only on the 32-bit binary — for 64-bit ones ld.so complains "wrong ELF class"):

```sh
CP15FIX=; [ -f "$GAMEDIR/cp15fix.so" ] && [ ! -e /proc/sys/abi/cp15_barrier ] && CP15FIX="$GAMEDIR/cp15fix.so"
LD_PRELOAD="$CP15FIX${LD_PRELOAD:+:$LD_PRELOAD}" ./ua_host "$GAMEDIR"
```

- Build: `build.sh` (zig on WSL). sha256 of the 2026-12-14 binary (built before the English message strings; rebuild to refresh): `51e8de4c1fe0b5fdafa39fa6eb264f42f07e3b5574f596b0d64939385684f69d`.
- `armtest.c`: reports the `AT_PLATFORM` and which old instructions raise SIGILL on the console.
- The definitive fix would be in the kernel (`CONFIG_ARMV8_DEPRECATED=y` + `CP15_BARRIER_EMULATION`/`SWP_EMULATION`/`SETEND_EMULATION`).

Authorship: doster00 (with Claude), 2026-12-14. CC0.
