#!/bin/bash
# Builds an intermediate libvulkan.so that logs vkCreateImage/Buffer/AllocateMemory (>= VKML_MIN_KB, default 1024).
# Usage: SYSROOT=<arm64 sysroot with vulkan/vulkan.h> ./build.sh   (on WSL/Linux, clang)
# On the device: LD_LIBRARY_PATH=<this folder>:$LD_LIBRARY_PATH (the host dlopen()s "libvulkan.so"; LD_PRELOAD does not catch it).
set -e
cd "$(dirname "$0")"
SR="${SYSROOT:?set SYSROOT}"
clang --target=aarch64-linux-gnu --sysroot="$SR" -O1 -fPIC -shared -Wl,-soname,libvulkan.so -o libvulkan.so vkmemlog.c -ldl -lpthread
file libvulkan.so
