#!/usr/bin/env python3
# poolmem.py <pid> <log>: resident (RAM) and swap/zram pages of each NVN pool (NVN_MEMORY_POOL_BOUND from the log)
# and of the largest anonymous regions of the process. Reads /proc/<pid>/pagemap (run with sudo). Guest address = host.
import re, struct, sys, collections
pid, log = sys.argv[1], sys.argv[2]
PG = 4096
pools = {}
for line in open(log, errors="replace"):
    m = re.search(r"NVN_MEMORY_POOL_BOUND address=0x([0-9a-f]+) size=0x([0-9a-f]+) flags=0x([0-9a-f]+)", line)
    if m: pools[int(m.group(1), 16)] = (int(m.group(2), 16), int(m.group(3), 16))
pm = open(f"/proc/{pid}/pagemap", "rb")
def count(lo, hi):
    pm.seek(lo // PG * 8); data = pm.read((hi - lo) // PG * 8); r = s = 0
    for (v,) in struct.iter_unpack("<Q", data):
        if v >> 63: r += 1
        elif (v >> 62) & 1: s += 1
    return r * 4, s * 4  # KiB
byflag = collections.defaultdict(lambda: [0, 0, 0, 0])
pool_pages = []
for a, (sz, fl) in sorted(pools.items()):
    r, s = count(a, a + sz); b = byflag[fl]; b[0] += 1; b[1] += sz // 1024; b[2] += r; b[3] += s
    pool_pages.append((a, a + sz))
print("== pools by flags: n virt_MiB ram_MiB swap_MiB")
tr = ts = 0
for fl, (n, v, r, s) in sorted(byflag.items()):
    print(f"0x{fl:02x} n={n:3d} virt={v/1024:7.1f} ram={r/1024:7.1f} swap={s/1024:7.1f}"); tr += r; ts += s
print(f"TOTAL pools ram={tr/1024:.1f} swap={ts/1024:.1f} MiB")
print("== anonymous regions >16 MiB: ram swap (MiB) [pool ram swap]")
for line in open(f"/proc/{pid}/maps"):
    f = line.split()
    if len(f) > 5: continue
    lo, hi = (int(x, 16) for x in f[0].split("-"))
    if hi - lo < 16 << 20: continue
    r, s = count(lo, hi)
    if r + s < 8192: continue
    pr = ps = 0
    for a, b in pool_pages:
        x, y = max(a, lo), min(b, hi)
        if x < y: q = count(x, y); pr += q[0]; ps += q[1]
    print(f"{f[0]} {f[1]} virt={(hi-lo)>>20}M ram={r/1024:.0f} swap={s/1024:.0f} pool={pr/1024:.0f}/{ps/1024:.0f}")
