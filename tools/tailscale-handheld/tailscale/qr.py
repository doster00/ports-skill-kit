#!/usr/bin/env python3
# Converts the QR from "tailscale up --qr" (Unicode half blocks, which the dArkOS
# console font lacks) into spaces with white/black background, 2 columns per
# module. Usage: qr.py tailscale_output_file
import sys

LIGHT_TOP = {"█": (1, 1), "▀": (1, 0), "▄": (0, 1), " ": (0, 0)}

rows = []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    line = line.rstrip("\n")
    if not line or any(c not in LIGHT_TOP for c in line):
        continue
    top = [LIGHT_TOP[c][0] for c in line]
    bot = [LIGHT_TOP[c][1] for c in line]
    rows += [top, bot]

n = int(sys.argv[2]) if len(sys.argv) > 2 else 2  # columns per module (2 with the 12x6 font, 1 with VGA8 8x8)
W, B, R = "\033[47m" + " " * n, "\033[40m" + " " * n, "\033[0m"
out = []
for r in rows:
    out.append("".join(W if v else B for v in r) + R)
print("\n".join(out))
