#!/usr/bin/env python3
# Converte o QR de "tailscale up --qr" (meios-blocos Unicode, que a fonte do
# console do dArkOS nao tem) em espacos com fundo branco/preto, 2 colunas por
# modulo. Uso: qr.py arquivo_saida_do_tailscale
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

n = int(sys.argv[2]) if len(sys.argv) > 2 else 2  # colunas por modulo (2 c/ fonte 12x6, 1 c/ VGA8 8x8)
W, B, R = "\033[47m" + " " * n, "\033[40m" + " " * n, "\033[0m"
out = []
for r in rows:
    out.append("".join(W if v else B for v in r) + R)
print("\n".join(out))
