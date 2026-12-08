#!/bin/bash
# Gera libvulkan.so intermediária que registra vkCreateImage/Buffer/AllocateMemory (>= VKML_MIN_KB, padrão 1024).
# Uso: SYSROOT=<sysroot arm64 com vulkan/vulkan.h> ./build.sh   (no WSL/Linux, clang)
# No aparelho: LD_LIBRARY_PATH=<esta pasta>:$LD_LIBRARY_PATH (o host faz dlopen("libvulkan.so"); LD_PRELOAD não pega).
set -e
cd "$(dirname "$0")"
SR="${SYSROOT:?defina SYSROOT}"
clang --target=aarch64-linux-gnu --sysroot="$SR" -O1 -fPIC -shared -Wl,-soname,libvulkan.so -o libvulkan.so vkmemlog.c -ldl -lpthread
file libvulkan.so
