#!/usr/bin/env python3
"""Gera uma copia do runner do GameMaker (libyoyo.so) que informa ao jogo o tamanho REAL da tela.

O runner devolve ao jogo (display_get_width/height) as variaveis g_DeviceWidth/g_DeviceHeight, que o GMLoader-Next nao
atualiza: ficam no valor inicial gravado no .data da biblioteca. Este script acha g_DeviceWidth pela tabela de simbolos do
ELF, confere que g_DeviceHeight vem logo depois e grava a resolucao pedida numa copia.

Uso: python3 patch-yoyo.py game.port <largura> <altura> <saida>
Se nao achar os simbolos, sai com erro (o launch.sh entao usa o runner original).
"""
import os, struct, sys, zipfile

RUNNER = 'lib/arm64-v8a/libyoyo.so'


def symbols(blob, wanted):
    """Endereco dos simbolos pedidos, pela secao .dynsym do ELF64 little-endian."""
    if blob[:6] != b'\x7fELF\x02\x01':
        return {}
    shoff, = struct.unpack_from('<Q', blob, 0x28)
    shentsize, shnum = struct.unpack_from('<HH', blob, 0x3a)
    found = {}
    for n in range(shnum):
        o = shoff + n * shentsize
        kind, = struct.unpack_from('<I', blob, o + 4)
        if kind != 11:                                  # SHT_DYNSYM
            continue
        off, size, link = struct.unpack_from('<QQI', blob, o + 0x18)
        stroff, = struct.unpack_from('<Q', blob, shoff + link * shentsize + 0x18)
        for s in range(off, off + size, 24):
            name, = struct.unpack_from('<I', blob, s)
            end = blob.index(b'\0', stroff + name)
            label = blob[stroff + name:end].decode('ascii', 'replace')
            if label in wanted:
                found[label], = struct.unpack_from('<Q', blob, s + 8)
    return found


def file_offset(blob, vaddr):
    """Converte endereco virtual em posicao no arquivo pelos segmentos PT_LOAD."""
    phoff, = struct.unpack_from('<Q', blob, 0x20)
    phentsize, phnum = struct.unpack_from('<HH', blob, 0x36)
    for n in range(phnum):
        o = phoff + n * phentsize
        kind, = struct.unpack_from('<I', blob, o)
        off, va, _, filesz = struct.unpack_from('<QQQQ', blob, o + 8)
        if kind == 1 and va <= vaddr < va + filesz:
            return vaddr - va + off
    return None


def patch(blob, w, h):
    sym = symbols(blob, {'g_DeviceWidth', 'g_DeviceHeight'})
    if len(sym) != 2 or sym['g_DeviceHeight'] != sym['g_DeviceWidth'] + 4:
        return None
    at = file_offset(blob, sym['g_DeviceWidth'])
    if at is None:
        return None
    return blob[:at] + struct.pack('<ii', w, h) + blob[at + 8:]


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(2)
    port, w, h, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    if not (160 <= w <= 8192 and 120 <= h <= 8192):
        sys.exit('resolucao invalida: %dx%d' % (w, h))
    new = patch(zipfile.ZipFile(port).read(RUNNER), w, h)
    if new is None:
        sys.exit('nao achei g_DeviceWidth/g_DeviceHeight neste libyoyo.so')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + '.new'
    open(tmp, 'wb').write(new)
    os.replace(tmp, out)
    print('libyoyo.so ajustado para %dx%d -> %s' % (w, h, out))
