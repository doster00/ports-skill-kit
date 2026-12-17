#!/bin/sh
# Builds on WSL (zig). Output: cp15fix.so armhf, glibc >= 2.17.
cd "$(dirname "$0")" && zig cc -target arm-linux-gnueabihf.2.17 -mcpu=cortex_a53 -shared -fPIC -O2 -o cp15fix.so cp15fix.c -ldl
# Test of the old instructions on the console: zig cc -target arm-linux-gnueabihf -o armtest armtest.c
