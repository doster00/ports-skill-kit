#!/usr/bin/env python3
"""framesum.py — origin: doster00's Olija port (2026-12-07); reads the UA_FRAME_LOG of ua_host (with our patch).
framesum.py frames.txt [from_s] [to_s] [target_ms]
Reads the ua_host UA_FRAME_LOG ("F <s> <ms> <gc>" per frame, "S <s> majflt .. pswpin .. rchar .. rbytes .. temp ..
cpu .. gpu .. ddr .." every 50 ms) and summarizes the window [from, to] (the phase window is not guessed: pass the
seconds of the phase you want).
Slow frame = more than 1.5 x target_ms (default: 1.5 x the median). For each slow frame it looks at the interval
[t - dt - 0.05, t + 0.05]: GC (counter changed), swap (pswpin rose), page (majflt rose without pswpin: file/SD),
read (rchar rose > 64 KB), none. It also shows temperature and clocks in the window.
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
    sys.exit("no frames in the window")
dts = sorted(f[1] for f in W)
med = st.median(dts)
alvo = float(sys.argv[4]) if len(sys.argv) > 4 else med
lim = 1.5 * alvo
dur = W[-1][0] - W[0][0] + W[0][1] / 1000
print(f"window {W[0][0]:.1f}-{W[-1][0]:.1f} s: {len(W)} frames, {len(W)/dur:.1f} fps, median {med:.1f} ms, "
      f"p90 {dts[int(len(dts)*.9)]:.1f}, p99 {dts[int(len(dts)*.99)]:.1f}, worst {dts[-1]:.1f} ms")
# frame-to-frame deviation (the felt "stutter" is variation, not just the average)
var = [abs(W[i][1] - W[i-1][1]) for i in range(1, len(W))]
print(f"variation between consecutive frames: median {st.median(var):.1f} ms, p90 {sorted(var)[int(len(var)*.9)]:.1f} ms")
hist = [(0, 20), (20, 30), (30, 40), (40, 50), (50, 70), (70, 100), (100, 200), (200, 1000), (1000, 1e9)]
print("histogram (ms):", "  ".join(f"{lo:g}-{hi:g}:{sum(lo <= d < hi for d in dts)}" for lo, hi in hist if hi < 1e9),
      f" >=1000:{sum(d >= 1000 for d in dts)}")

def window_s(t0, t1):
    xs = [s for s in S if t0 <= s["t"] <= t1]
    return xs

def delta(xs, k):
    return xs[-1][k] - xs[0][k] if len(xs) >= 2 else 0

slow = [f for f in W if f[1] > lim]
cat = {"GC": 0, "swap": 0, "page": 0, "read": 0, "none": 0}
cat_ms = dict.fromkeys(cat, 0.0)
prev_gc = {}
for i, f in enumerate(F):
    prev_gc[f[0]] = F[i-1][2] if i else f[2]
lines = []
for t, dt, gc in slow:
    xs = window_s(t - dt / 1000 - 0.05, t + 0.05)
    tags = []
    if gc >= 0 and prev_gc.get(t, gc) >= 0 and gc != prev_gc.get(t, gc): tags.append("GC")
    if delta(xs, "pswpin") > 0: tags.append("swap")
    if delta(xs, "majflt") > delta(xs, "pswpin"): tags.append("page")
    if delta(xs, "rchar") > 65536: tags.append("read")
    c = tags[0] if tags else "none"
    cat[c] += 1; cat_ms[c] += dt - alvo
    lines.append(f"  {t:8.2f} s {dt:8.1f} ms  gc {gc}  majflt +{delta(xs,'majflt')} pswpin +{delta(xs,'pswpin')} "
                  f"rchar +{delta(xs,'rchar')//1024} KB  temp {xs[-1]['temp']/1000 if xs else 0:.1f}  {' '.join(tags) or '-'}")
print(f"slow frames (> {lim:.1f} ms): {len(slow)} ({100*len(slow)/len(W):.1f}%), extra time {sum(cat_ms.values())/1000:.2f} s")
print("  cause (first tag wins: GC > swap > page > read):",
      "  ".join(f"{k} {v} ({cat_ms[k]/1000:.2f} s)" for k, v in cat.items()))
gcs = [f[2] for f in W if f[2] >= 0]
if gcs: print(f"GC in the window: {gcs[-1]-gcs[0]} collections")
xs = window_s(W[0][0], W[-1][0])
if xs:
    for k in ("temp", "cpu", "gpu", "ddr"):
        v = [s[k] for s in xs]
        print(f"{k}: {min(v)} .. {max(v)}  (values: {sorted(set(v))[:6]})")
    print(f"majflt +{delta(xs,'majflt')}  pswpin +{delta(xs,'pswpin')}  rchar +{delta(xs,'rchar')//1048576} MB  "
          f"read_bytes +{delta(xs,'rbytes')//1048576} MB")
n = int(sys.argv[5]) if len(sys.argv) > 5 else 25
print(f"worst {min(n, len(slow))} slow frames:")
for l in sorted(lines, key=lambda s: -float(s.split()[2]))[:n]:
    print(l)
