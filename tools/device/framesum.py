#!/usr/bin/env python3
"""framesum.py — origem: port Olija de doster00 (07/12/2026); lê o UA_FRAME_LOG do ua_host com patch nosso.
framesum.py frames.txt [de_s] [ate_s] [alvo_ms]
Lê o UA_FRAME_LOG do ua_host ("F <s> <ms> <gc>" por quadro, "S <s> majflt .. pswpin .. rchar .. rbytes .. temp ..
cpu .. gpu .. ddr .." a cada 50 ms) e resume a janela [de, ate] (padrão: tudo depois da última travada >= 1 s antes
da metade do log não é adivinhado: passe os segundos da fase).
Quadro lento = mais que 1,5 x alvo_ms (padrão: 1,5 x a mediana). Para cada quadro lento, olha o intervalo
[t - dt - 0,05, t + 0,05]: GC (contador mudou), swap (pswpin subiu), página (majflt subiu sem pswpin: arquivo/SD),
leitura (rchar subiu > 64 KB), nada. Mostra também temperatura e relógios na janela.
"""
import sys, statistics as st

path = sys.argv[1]
a = float(sys.argv[2]) if len(sys.argv) > 2 else 0
b = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
F, S = [], []
for l in open(path, errors="replace"):
    p = l.split()
    try:
        if p[0] == "F" and len(p) == 4:
            F.append((float(p[1]), float(p[2]), int(p[3])))
        elif p[0] == "S" and len(p) == 18:
            d = dict(zip(p[2::2], (int(x) for x in p[3::2])))
            d["t"] = float(p[1]); S.append(d)
    except ValueError:
        pass
W = [f for f in F if a <= f[0] <= b]
if not W:
    sys.exit("sem quadros na janela")
dts = sorted(f[1] for f in W)
med = st.median(dts)
alvo = float(sys.argv[4]) if len(sys.argv) > 4 else med
lim = 1.5 * alvo
dur = W[-1][0] - W[0][0] + W[0][1] / 1000
print(f"janela {W[0][0]:.1f}-{W[-1][0]:.1f} s: {len(W)} quadros, {len(W)/dur:.1f} fps, mediana {med:.1f} ms, "
      f"p90 {dts[int(len(dts)*.9)]:.1f}, p99 {dts[int(len(dts)*.99)]:.1f}, pior {dts[-1]:.1f} ms")
# desvio de quadro a quadro (o "engasgo" sentido é variação, não só média)
var = [abs(W[i][1] - W[i-1][1]) for i in range(1, len(W))]
print(f"variação entre quadros seguidos: mediana {st.median(var):.1f} ms, p90 {sorted(var)[int(len(var)*.9)]:.1f} ms")
hist = [(0, 20), (20, 30), (30, 40), (40, 50), (50, 70), (70, 100), (100, 200), (200, 1000), (1000, 1e9)]
print("histograma (ms):", "  ".join(f"{lo:g}-{hi:g}:{sum(lo <= d < hi for d in dts)}" for lo, hi in hist if hi < 1e9),
      f" >=1000:{sum(d >= 1000 for d in dts)}")

def janela_s(t0, t1):
    xs = [s for s in S if t0 <= s["t"] <= t1]
    return xs

def delta(xs, k):
    return xs[-1][k] - xs[0][k] if len(xs) >= 2 else 0

lent = [f for f in W if f[1] > lim]
cat = {"GC": 0, "swap": 0, "pagina": 0, "leitura": 0, "nada": 0}
cat_ms = dict.fromkeys(cat, 0.0)
prev_gc = {}
for i, f in enumerate(F):
    prev_gc[f[0]] = F[i-1][2] if i else f[2]
linhas = []
for t, dt, gc in lent:
    xs = janela_s(t - dt / 1000 - 0.05, t + 0.05)
    tags = []
    if gc >= 0 and prev_gc.get(t, gc) >= 0 and gc != prev_gc.get(t, gc): tags.append("GC")
    if delta(xs, "pswpin") > 0: tags.append("swap")
    if delta(xs, "majflt") > delta(xs, "pswpin"): tags.append("pagina")
    if delta(xs, "rchar") > 65536: tags.append("leitura")
    c = tags[0] if tags else "nada"
    cat[c] += 1; cat_ms[c] += dt - alvo
    linhas.append(f"  {t:8.2f} s {dt:8.1f} ms  gc {gc}  majflt +{delta(xs,'majflt')} pswpin +{delta(xs,'pswpin')} "
                  f"rchar +{delta(xs,'rchar')//1024} KB  temp {xs[-1]['temp']/1000 if xs else 0:.1f}  {' '.join(tags) or '-'}")
print(f"quadros lentos (> {lim:.1f} ms): {len(lent)} ({100*len(lent)/len(W):.1f}%), tempo a mais {sum(cat_ms.values())/1000:.2f} s")
print("  causa (primeira marca: GC > swap > página > leitura):",
      "  ".join(f"{k} {v} ({cat_ms[k]/1000:.2f} s)" for k, v in cat.items()))
gcs = [f[2] for f in W if f[2] >= 0]
if gcs: print(f"GC na janela: {gcs[-1]-gcs[0]} coletas")
xs = janela_s(W[0][0], W[-1][0])
if xs:
    for k in ("temp", "cpu", "gpu", "ddr"):
        v = [s[k] for s in xs]
        print(f"{k}: {min(v)} .. {max(v)}  (valores: {sorted(set(v))[:6]})")
    print(f"majflt +{delta(xs,'majflt')}  pswpin +{delta(xs,'pswpin')}  rchar +{delta(xs,'rchar')//1048576} MB  "
          f"read_bytes +{delta(xs,'rbytes')//1048576} MB")
n = int(sys.argv[5]) if len(sys.argv) > 5 else 25
print(f"piores {min(n, len(lent))} quadros lentos:")
for l in sorted(linhas, key=lambda s: -float(s.split()[2]))[:n]:
    print(l)
