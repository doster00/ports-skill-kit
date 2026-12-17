# Arch-R: port armv7 com Mono cai com SIGILL logo ao iniciar (barreira CP15)

**Escopo:** ports de 32 bits (pmunity rota `android` armv7/`ua_host`, e qualquer JIT/binário ARMv6) em kernel arm64 sem
`CONFIG_ARMV8_DEPRECATED`. Medido no Arch-R 3.2.0 (20261207, kernel 7.3.7) no RG43H, 14/12/2026, Monster Sanctuary.

## Sintoma

`log.txt` do port: Unity sobe, GL inicia, e o Mono morre em `System.IO.TextWriter/NullTextWriter..ctor` (dentro de
`UnityLogWriter.Init`) com `Got a SIGILL while executing native code`, `game exited (255)`. Sem linha no dmesg (o Mono
trata o sinal). O mesmo pacote roda no dArkOS.

## Causa (provada)

- Fonte do Arch-R: `projects/ArchR/devices/RK3562/linux/linux.aarch64.conf` tem `# CONFIG_ARMV8_DEPRECATED is not set`;
  no console falta `/proc/sys/abi/cp15_barrier`.
- `tools/device/cp15fix/armtest.c` no console: `mcr p15` (barreira), `swp` e `setend` → SIGILL; `dmb` ok.
- Com o calço, o log mostrou a instrução: `0xee070fba` = `mcr p15,0,r0,c7,c10,5`, emitida pelo JIT do Mono do Unity
  2018.4 (Android armv7), apesar de o cpuinfo de 32 bits estar normal (`(v8l)`). Por que o Mono não usa `dmb` não foi apurado.
- `/usr/lib32` (pacote `lib32`) e `/usr/lib/ld-linux-armhf.so.3` existem no Arch-R: falta de userland 32 bits NÃO é a causa.

## Correção

`tools/device/cp15fix/` (`cp15fix.so` + trecho do launcher no README). Monster Sanctuary no Arch-R: ~59 fps, RSS 482 MB,
sem swap, com o calço (14/12/2026). Correção definitiva: ligar as emulações no kernel do Arch-R (PR a propor).

Outros ports nossos da mesma rota (Olija, Haiku, Graveyard Keeper GOG, Moonlighter…) devem ter o mesmo problema no Arch-R.
