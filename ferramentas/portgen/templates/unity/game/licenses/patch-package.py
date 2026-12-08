#!/usr/bin/env python3
"""Gera o loader unity6-gles3 deste port a partir do loader original (unity6-gles3.orig).

O loader (do projeto NextOS) guarda o nome do pacote Android do jogo para o qual foi feito
(24 bytes reservados) e responde com ele a Context.getPackageName() e nos caminhos
de dados. Nomes com mais de 23 letras NAO cabem nos 24 bytes.
Por isso este script:
  1. grava o nome novo em uma area livre (zeros) do mesmo segmento, em 0x50f20;
  2. redireciona as 2 unicas referencias ao nome antigo (pares adrp+add em 0x34120 e 0x3db30) para o novo.
Nada mais e alterado. O tamanho do nome nao e usado em nenhum outro lugar (e medido em tempo de execucao).

Uso: python3 patch-package.py unity6-gles3.orig unity6-gles3 <pacote.do.jogo>
"""
import hashlib, struct, sys

ORIG_SHA = '8f2a0f02ed2e66820d61f2f1c4e20aabc63b679fb77ad78bc8ae05a74b7019c8'
OLD_OFF = 0x58018          # vaddr == offset neste segmento (LOAD R+X, offset 0)
FREE = 0x50f20             # 268 bytes de zeros a partir de 0x50f1c
FREE_MAX = 0x50f1c + 268
REFS = (0x34120, 0x3db30)  # adrp; o add vem logo depois

src, dst = sys.argv[1], sys.argv[2]
pkg = sys.argv[3].encode() + b'\0'

d = bytearray(open(src, 'rb').read())
if hashlib.sha256(d).hexdigest() != ORIG_SHA:
    sys.exit('binario diferente do original esperado')
OLD = bytes(d[OLD_OFF:d.index(0, OLD_OFF)])
assert OLD and d.count(OLD) == 1, 'nome antigo nao esta onde esperado'
assert FREE + len(pkg) <= FREE_MAX and not any(d[FREE:FREE + len(pkg)]), 'area livre ocupada ou pequena demais'


def adrp_add(off):
    """Confere o par adrp+add em `off` e devolve (registrador, destino calculado)."""
    w1, w2 = struct.unpack_from('<II', d, off)
    assert (w1 & 0x9f000000) == 0x90000000 and (w2 & 0xff800000) == 0x91000000
    rd = w1 & 31
    assert (w2 >> 5) & 31 == rd and w2 & 31 == rd
    imm = (((w1 >> 5) & 0x7ffff) << 2) | ((w1 >> 29) & 3)
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, ((off & ~0xfff) + (imm << 12)) + ((w2 >> 10) & 0xfff)


for r in REFS:
    rd, target = adrp_add(r)
    assert target == OLD_OFF, 'referencia %#x nao aponta para o nome antigo (%#x)' % (r, target)

d[FREE:FREE + len(pkg)] = pkg
for r in REFS:
    rd, _ = adrp_add(r)
    imm = ((FREE & ~0xfff) - (r & ~0xfff)) >> 12
    adrp = 0x90000000 | ((imm & 3) << 29) | (((imm >> 2) & 0x7ffff) << 5) | rd
    add = 0x91000000 | ((FREE & 0xfff) << 10) | (rd << 5) | rd
    struct.pack_into('<II', d, r, adrp, add)
    assert adrp_add(r) == (rd, FREE)

open(dst, 'wb').write(d)
print('ok: %s -> %s' % (pkg[:-1].decode(), hashlib.sha256(d).hexdigest()))
