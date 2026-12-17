# cp15fix.so — SIGILL de barreira CP15 em kernel arm64 sem emulação

Kernels arm64 compilados sem `CONFIG_ARMV8_DEPRECATED` (Arch-R 3.2.0, RK3562, kernel 7.3.7) dão **SIGILL** em
programas de 32 bits que usam as instruções antigas do ARMv6: barreira `mcr p15,0,Rt,c7,c10,5` (e c7,c10,4 / c7,c5,4),
`SWP` e `SETEND`. Sinal claro: falta `/proc/sys/abi/cp15_barrier`. O dArkOS (kernel da Rockchip) emula, por isso o mesmo
port funciona lá.

`cp15fix.so` (armhf, `LD_PRELOAD` só no processo de 32 bits) instala um tratador de SIGILL antes de todos, intercepta
`sigaction`/`signal` de SIGILL para continuar na frente (o do programa vira o "próximo"), troca a barreira pela
equivalente ARMv7 (`dmb ish`/`dsb ish`/`isb`) no próprio código (ARM e Thumb) e segue. Qualquer outra instrução é
registrada (`[cp15fix] SIGILL nao tratado em ...`) e repassada ao tratador do programa. Não emula SWP/SETEND.

Uso no launcher (só onde não há emulação, só no binário de 32 bits — nos de 64 bits o ld.so reclama "wrong ELF class"):

```sh
CP15FIX=; [ -f "$GAMEDIR/cp15fix.so" ] && [ ! -e /proc/sys/abi/cp15_barrier ] && CP15FIX="$GAMEDIR/cp15fix.so"
LD_PRELOAD="$CP15FIX${LD_PRELOAD:+:$LD_PRELOAD}" ./ua_host "$GAMEDIR"
```

- Compilar: `build.sh` (zig no WSL). sha256 do binário de 14/12/2026: `51e8de4c1fe0b5fdafa39fa6eb264f42f07e3b5574f596b0d64939385684f69d`.
- `armtest.c`: diz o `AT_PLATFORM` e quais instruções antigas dão SIGILL no console.
- Correção definitiva seria no kernel (`CONFIG_ARMV8_DEPRECATED=y` + `CP15_BARRIER_EMULATION`/`SWP_EMULATION`/`SETEND_EMULATION`).

Autoria: doster00 (com Claude), 14/12/2026. CC0.
