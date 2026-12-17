# Arch-R: armv7 port with Mono dies with SIGILL right at startup (CP15 barrier)

**Scope:** 32-bit ports (pmunity `android` armv7 route/`ua_host`, and any ARMv6 JIT/binary) on an arm64 kernel without
`CONFIG_ARMV8_DEPRECATED`. Measured on Arch-R 3.2.0 (20261207, kernel 7.3.7) on the RG43H, 2026-12-14, Monster Sanctuary.

## Symptom

The port's `log.txt`: Unity comes up, GL starts, and Mono dies in `System.IO.TextWriter/NullTextWriter..ctor` (inside
`UnityLogWriter.Init`) with `Got a SIGILL while executing native code`, `game exited (255)`. No line in dmesg (Mono
handles the signal). The same package runs on dArkOS.

## Cause (proven)

- Arch-R source: `projects/ArchR/devices/RK3562/linux/linux.aarch64.conf` has `# CONFIG_ARMV8_DEPRECATED is not set`;
  on the console `/proc/sys/abi/cp15_barrier` is missing.
- `tools/device/cp15fix/armtest.c` on the console: `mcr p15` (barrier), `swp` and `setend` → SIGILL; `dmb` ok.
- With the shim, the log showed the instruction: `0xee070fba` = `mcr p15,0,r0,c7,c10,5`, emitted by the Unity 2018.4
  Mono JIT (Android armv7), even though the 32-bit cpuinfo looks normal (`(v8l)`). Why Mono does not use `dmb` was not determined.
- `/usr/lib32` (the `lib32` package) and `/usr/lib/ld-linux-armhf.so.3` exist on Arch-R: missing 32-bit userland is NOT the cause.

## Fix

`tools/device/cp15fix/` (`cp15fix.so` + launcher snippet in the README). Monster Sanctuary on Arch-R: ~59 fps, RSS 482 MB,
no swap, with the shim (2026-12-14). The definitive fix is enabling the emulations in the Arch-R kernel (PR to be proposed).

Other ports of ours on the same route (Olija, Haiku, Graveyard Keeper GOG, Moonlighter…) should have the same problem on Arch-R.
