#!/usr/bin/env python3
"""Generates this port's unity6-gles3 loader from the original loader (unity6-gles3.orig).

The loader (from the NextOS project) stores the Android package name of the game it was made for
(24 reserved bytes) and answers Context.getPackageName() and the data paths with it.
Names longer than 23 characters do NOT fit in the 24 bytes.
So this script:
  1. writes the new name into a free (zeroed) area of the same segment, at 0x50f20;
  2. redirects the only 2 references to the old name (adrp+add pairs at 0x34120 and 0x3db30) to the new one.
Nothing else is changed. The name length is not used anywhere else (it is measured at run time).

Usage: python3 patch-package.py unity6-gles3.orig unity6-gles3 <game.package.name>
"""
import hashlib, struct, sys

ORIG_SHA = '8f2a0f02ed2e66820d61f2f1c4e20aabc63b679fb77ad78bc8ae05a74b7019c8'
OLD_OFF = 0x58018          # vaddr == offset in this segment (LOAD R+X, offset 0)
FREE = 0x50f20             # 268 zero bytes starting at 0x50f1c
FREE_MAX = 0x50f1c + 268
REFS = (0x34120, 0x3db30)  # adrp; the add follows right after

src, dst = sys.argv[1], sys.argv[2]
pkg = sys.argv[3].encode() + b'\0'

d = bytearray(open(src, 'rb').read())
if hashlib.sha256(d).hexdigest() != ORIG_SHA:
    sys.exit('binary differs from the expected original')
OLD = bytes(d[OLD_OFF:d.index(0, OLD_OFF)])
assert OLD and d.count(OLD) == 1, 'old name is not where expected'
assert FREE + len(pkg) <= FREE_MAX and not any(d[FREE:FREE + len(pkg)]), 'free area occupied or too small'


def adrp_add(off):
    """Checks the adrp+add pair at `off` and returns (register, computed target)."""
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
    assert target == OLD_OFF, 'reference %#x does not point to the old name (%#x)' % (r, target)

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
