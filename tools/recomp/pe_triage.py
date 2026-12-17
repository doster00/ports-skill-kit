#!/usr/bin/env python3
"""Static-recompilation triage of an x86-64 PE (read-only).
Usage: python3 -I pe_triage.py FILE.exe [--no-disasm]
"""
import struct, sys, collections
from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CS_GRP_JUMP
from capstone import x86_const as X

path = sys.argv[1]
d = open(path, 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]
assert d[pe:pe+4] == b'PE\0\0'
machine, nsec = struct.unpack_from('<HH', d, pe+4)
optsz = struct.unpack_from('<H', d, pe+20)[0]
opt = pe + 24
magic = struct.unpack_from('<H', d, opt)[0]
print(f'file: {path}  size: {len(d)/1e6:.1f} MB  machine=0x{machine:x}  magic=0x{magic:x}')
if machine != 0x8664:
    print('NOT x86-64 -> outside the Recomp-Framework'); sys.exit()
imagebase = struct.unpack_from('<Q', d, opt+24)[0]
ndirs = struct.unpack_from('<I', d, opt+108)[0]
dirs = [struct.unpack_from('<II', d, opt+112+8*i) for i in range(ndirs)]
secs = []
so = opt + optsz
for i in range(nsec):
    name = d[so+40*i:so+40*i+8].rstrip(b'\0').decode(errors='replace')
    vsz, va, rsz, rptr = struct.unpack_from('<IIII', d, so+40*i+8)
    ch = struct.unpack_from('<I', d, so+40*i+36)[0]
    secs.append((name, va, vsz, rptr, rsz, ch))
print(f'imagebase=0x{imagebase:x}')
for s in secs:
    print(f'  section {s[0]:8s} va=0x{s[1]:08x} vsize={s[2]/1e6:7.2f} MB  {"EXEC" if s[5] & 0x20000000 else ""}')

def off(rva):
    for n, va, vsz, rp, rs, ch in secs:
        if va <= rva < va + max(vsz, rs):
            return rp + rva - va
    return None
def cstr(rva):
    o = off(rva); e = d.index(b'\0', o); return d[o:e].decode(errors='replace')

# imports
imp_rva = dirs[1][0]
imports = collections.OrderedDict()
o = off(imp_rva)
while True:
    oft, ts, fc, nm, ft = struct.unpack_from('<IIIII', d, o)
    if not nm: break
    dll = cstr(nm); fns = []
    t = off(oft or ft)
    while True:
        v = struct.unpack_from('<Q', d, t)[0]
        if not v: break
        fns.append(f'#{v & 0xffff}' if v >> 63 else cstr((v & 0x7fffffff) + 2))
        t += 8
    imports[dll] = fns; o += 20
tot = sum(len(v) for v in imports.values())
print(f'\nimports: {len(imports)} DLLs, {tot} functions')
for dll, fns in imports.items():
    show = ', '.join(fns[:12]) + (' …' if len(fns) > 12 else '')
    print(f'  {dll:28s} {len(fns):4d}  {show}')
# delay imports
if ndirs > 13 and dirs[13][0]:
    print('  (has delay-imports)')
print(f'TLS: {"yes" if dirs[9][0] else "no"}   relocations: {dirs[5][1]} bytes   exceptions(.pdata): {dirs[3][1]//12} entries')

# functions from .pdata (dropping duplicate chained entries)
p = off(dirs[3][0]); n = dirs[3][1] // 12
funcs = {}
for i in range(n):
    b, e, u = struct.unpack_from('<III', d, p + 12*i)
    funcs.setdefault(b, e)
starts = sorted(funcs)
sizes = [funcs[s] - s for s in starts]
print(f'functions (.pdata, unique starts): {len(starts)}  code covered: {sum(sizes)/1e6:.1f} MB  largest: {max(sizes)/1e3:.0f} KB')
big = sorted(zip(sizes, starts), reverse=True)[:8]
print('  largest: ' + ', '.join(f'{imagebase+s:x}({z//1024}K)' for z, s in big))

# useful strings
for pat in [b'GameMaker', b'YoYo', b'steam_api', b'Galaxy', b'galaxy', b'IDXGI', b'd3dcompiler', b'D3DCompile', b'XAudio', b'XInput', b'SDL', b'GLSL', b'#version', b'AVX', b'vulkan']:
    c = d.count(pat)
    if c: print(f'  string {pat.decode():14s} x{c}')

if '--no-disasm' in sys.argv: sys.exit()
md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True; md.skipdata = True
grp_names = {X.X86_GRP_AVX: 'AVX', X.X86_GRP_AVX2: 'AVX2', X.X86_GRP_AVX512: 'AVX512', X.X86_GRP_FMA: 'FMA',
             X.X86_GRP_F16C: 'F16C', X.X86_GRP_SSE42: 'SSE4.2', X.X86_GRP_SSE41: 'SSE4.1', X.X86_GRP_SSSE3: 'SSSE3',
             X.X86_GRP_BMI: 'BMI', X.X86_GRP_BMI2: 'BMI2', X.X86_GRP_MMX: 'MMX', X.X86_GRP_FPU: 'x87',
             X.X86_GRP_AES: 'AES', X.X86_GRP_SHA: 'SHA', X.X86_GRP_ADX: 'ADX'}
grp = collections.Counter(); grp_funcs = collections.defaultdict(set); mn = collections.Counter()
sse42_str = {'pcmpistri', 'pcmpistrm', 'pcmpestri', 'pcmpestrm'}
special = collections.Counter(); ninsn = 0; indjmp = 0; indcall = 0; bad = 0
for s in starts:
    e = funcs[s]; o = off(s)
    if o is None: continue
    for ins in md.disasm(d[o:o + (e - s)], imagebase + s):
        if ins.id == 0: bad += 1; continue
        ninsn += 1
        gs = ins.groups
        for g in gs:
            if g in grp_names:
                grp[grp_names[g]] += 1; grp_funcs[grp_names[g]].add(s)
        m = ins.mnemonic
        if m in sse42_str: special['SSE4.2 string ' + m] += 1
        if m in ('rdtsc', 'rdtscp', 'cpuid', 'syscall', 'int', 'int3', 'xgetbv', 'rdrand', 'lock cmpxchg16b', 'cmpxchg16b', 'xbegin'):
            special[m] += 1
        if m == 'jmp' and ins.operands and ins.operands[0].type != X.X86_OP_IMM: indjmp += 1
        if m == 'call' and ins.operands and ins.operands[0].type != X.X86_OP_IMM: indcall += 1
        if gs and (X.X86_GRP_AVX in gs or X.X86_GRP_AVX2 in gs or X.X86_GRP_FMA in gs): mn[m] += 1
print(f'\ninstructions decoded: {ninsn}  undecoded: {bad}')
print(f'indirect jumps (switch/tail): {indjmp}   indirect calls: {indcall}')
for k in ['AVX', 'AVX2', 'FMA', 'F16C', 'AVX512', 'SSE4.2', 'SSE4.1', 'SSSE3', 'BMI', 'BMI2', 'AES', 'SHA', 'ADX', 'MMX', 'x87']:
    if grp[k]: print(f'  {k:7s} {grp[k]:8d} instructions in {len(grp_funcs[k]):6d} functions')
for k, v in special.most_common(): print(f'  {k}: {v}')
if mn: print('  most common AVX/FMA: ' + ', '.join(f'{k}={v}' for k, v in mn.most_common(15)))
