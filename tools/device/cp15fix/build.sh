#!/bin/sh
# Compila no WSL (zig). Saída: cp15fix.so armhf, glibc >= 2.17.
cd "$(dirname "$0")" && zig cc -target arm-linux-gnueabihf.2.17 -mcpu=cortex_a53 -shared -fPIC -O2 -o cp15fix.so cp15fix.c -ldl
# Teste das instruções antigas no console: zig cc -target arm-linux-gnueabihf -o armtest armtest.c
