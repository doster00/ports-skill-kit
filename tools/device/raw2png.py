#!/usr/bin/env python3
"""Captura crua (kmsgrab, glReadPixels, fbdev) -> PNG, só com a biblioteca padrão.

Uso: raw2png.py <arquivo> <largura>x<altura> [rgb|rgba|bgra|bgrx] [--flip] [saida.png]
- rgb: 3 bytes por pixel (kmsgrab rgb24); rgba: 4 bytes (glReadPixels); bgra/bgrx: framebuffer DRM/fbdev.
- --flip: inverte na vertical (glReadPixels lê de baixo para cima).
Une rgb2png.py (Crypt Custodian/Aggelos) e rgba2png.py (Animal Well) dos ports de doster00.
"""
import struct, sys, zlib

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flip = "--flip" in sys.argv
if len(args) < 2:
    sys.exit(__doc__)
src, size = args[0], args[1]
fmt = args[2] if len(args) > 2 and args[2] in ("rgb", "rgba", "bgra", "bgrx") else "rgb"
dst = args[-1] if args[-1].endswith(".png") else src.rsplit(".", 1)[0] + ".png"
w, h = map(int, size.lower().split("x"))
bpp = 3 if fmt == "rgb" else 4
raw = open(src, "rb").read()
if len(raw) < w * h * bpp:
    sys.exit(f"{len(raw)} bytes; esperado {w * h * bpp} para {w}x{h} {fmt}")
rows = []
for y in (range(h - 1, -1, -1) if flip else range(h)):
    line = raw[y * w * bpp:(y + 1) * w * bpp]
    if fmt in ("bgra", "bgrx"):
        b = bytearray(line)
        b[0::4], b[2::4] = line[2::4], line[0::4]
        if fmt == "bgrx":
            b[3::4] = b"\xff" * w
        line = bytes(b)
    rows.append(b"\0" + line)
chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
color = 2 if bpp == 3 else 6
png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, color, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b""))
open(dst, "wb").write(png)
print(dst)
