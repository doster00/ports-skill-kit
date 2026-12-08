#!/usr/bin/env python3
"""Mede a fronteira código do jogo (gml_*) x runner num .exe GameMaker YYC x86-64 (somente leitura).
Uso: python3 -I yyc_scan.py JOGO.exe
"""
import struct, sys, re, collections, bisect
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone import x86_const as X

d = open(sys.argv[1], 'rb').read()
pe = struct.unpack_from('<I', d, 0x3c)[0]
nsec = struct.unpack_from('<H', d, pe + 6)[0]
optsz = struct.unpack_from('<H', d, pe + 20)[0]
opt = pe + 24
base = struct.unpack_from('<Q', d, opt + 24)[0]
dirs = [struct.unpack_from('<II', d, opt + 112 + 8 * i) for i in range(16)]
secs = []
so = opt + optsz
for i in range(nsec):
    name = d[so + 40 * i:so + 40 * i + 8].rstrip(b'\0').decode()
    vsz, va, rsz, rp = struct.unpack_from('<IIII', d, so + 40 * i + 8)
    secs.append((name, va, vsz, rp, rsz))
def off(rva):
    for n, va, vsz, rp, rs in secs:
        if va <= rva < va + min(max(vsz, rs), rs if rs else vsz): return rp + rva - va
    return None
def rva_of_off(o):
    for n, va, vsz, rp, rs in secs:
        if rp <= o < rp + rs: return va + o - rp
    return None
text = next(s for s in secs if s[0] == '.text')
tlo, thi = text[1], text[1] + text[2]

# funções pela .pdata
p = off(dirs[3][0]); funcs = {}
for i in range(dirs[3][1] // 12):
    b, e, u = struct.unpack_from('<III', d, p + 12 * i)
    funcs.setdefault(b, e)
starts = sorted(funcs)
def func_of(rva):
    i = bisect.bisect_right(starts, rva) - 1
    return starts[i] if i >= 0 and rva < funcs[starts[i]] else None

# nomes gml_* -> endereço: procurar qwords que apontam para a string e um qword vizinho que aponta para função
names = {}
for m in re.finditer(rb'gml_(Object|Script|GlobalScript|RoomCC)_[A-Za-z0-9_]+\0', d):
    r = rva_of_off(m.start())
    if r: names[base + r] = m.group()[:-1].decode()
print(f'strings gml_*: {len(names)}')
ptrs = collections.defaultdict(list)  # va da string -> offsets onde aparece como ponteiro
for n, va, vsz, rp, rs in secs:
    if n not in ('.data', '.rdata'): continue
    for o in range(rp, rp + rs - 8, 8):
        v = struct.unpack_from('<Q', d, o)[0]
        if v in names: ptrs[v].append(o)
print(f'strings referenciadas por ponteiro alinhado: {len(ptrs)}')
gml = {}  # rva função -> nome
layouts = collections.Counter()
for sva, offs in ptrs.items():
    for o in offs:
        for delta in (8, -8, 16, -16, 24):
            v = struct.unpack_from('<Q', d, o + delta)[0]
            if base + tlo <= v < base + thi and (v - base) in funcs:
                gml.setdefault(v - base, names[sva]); layouts[delta] += 1
                break
print(f'funções gml ligadas a nome: {len(gml)}   (posição do ponteiro de função relativa ao nome: {dict(layouts)})')
gsize = sum(funcs[f] - f for f in gml)
allsize = sum(funcs[f] - f for f in starts)
print(f'código gml_* nomeado: {gsize/1e6:.1f} MB de {allsize/1e6:.1f} MB ({100*gsize/allsize:.0f}%)')

# chamadas diretas a partir do código gml
md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True; md.skipdata = True
callers = collections.defaultdict(set)   # alvo -> funções gml que chamam
ncalls = collections.Counter()
indirect = 0; rip_data = 0; imports_called = collections.Counter()
iat_lo, iat_hi = dirs[12][0], dirs[12][0] + dirs[12][1]
def scan(fstarts, record):
    global indirect
    for f in fstarts:
        o = off(f)
        for ins in md.disasm(d[o:o + funcs[f] - f], base + f):
            if ins.id == 0: continue
            if ins.mnemonic == 'call':
                op = ins.operands[0]
                if op.type == X.X86_OP_IMM:
                    t = op.imm - base
                    record(f, t)
                elif op.type == X.X86_OP_MEM and op.mem.base == X.X86_REG_RIP:
                    t = ins.address + ins.size + op.mem.disp - base
                    if iat_lo <= t < iat_hi: imports_called['IAT'] += 1
                    else: indirect += 1
                else: indirect += 1
def rec_gml(f, t):
    ncalls[t] += 1; callers[t].add(f)
scan(sorted(gml), rec_gml)
targets = [t for t in ncalls if t not in gml]
print(f'\nchamadas diretas saindo do código gml: {sum(ncalls[t] for t in targets)} para {len(targets)} funções fora do gml')
print(f'chamadas gml->gml: {sum(ncalls[t] for t in ncalls if t in gml)}   indiretas: {indirect}   via import: {imports_called["IAT"]}')

# quem mais chama esses alvos? (alvo chamado também pelo resto = runner; só pelo gml = auxiliar gerado pelo YYC)
non_gml = [f for f in starts if f not in gml]
other_callers = collections.Counter()
tset = set(targets)
def rec_other(f, t):
    if t in tset: other_callers[t] += 1
scan(non_gml, rec_other)
only_gml = [t for t in targets if other_callers[t] == 0]
shared = [t for t in targets if other_callers[t] > 0]
print(f'  alvos também chamados pelo runner: {len(shared)}  (tamanho {sum(funcs.get(t,t)-t for t in shared)/1e3:.0f} KB)')
print(f'  alvos chamados só pelo gml (auxiliares/templates do YYC): {len(only_gml)}  (tamanho {sum(funcs.get(t,t)-t for t in only_gml)/1e3:.0f} KB)')
print('  alvos mais chamados (endereço, chamadas, funções gml que chamam, chamadas do resto):')
for t in sorted(targets, key=lambda t: -ncalls[t])[:30]:
    print(f'    {base+t:x}  {ncalls[t]:7d}  {len(callers[t]):5d}  {other_callers[t]:6d}  tam={funcs.get(t,t)-t}')
# cobertura: quantos alvos para cobrir 90%/99% das chamadas
tot = sum(ncalls[t] for t in targets); acc = 0
for i, t in enumerate(sorted(targets, key=lambda t: -ncalls[t]), 1):
    acc += ncalls[t]
    if acc >= 0.9 * tot and 'p90' not in globals(): p90 = i
    if acc >= 0.99 * tot: print(f'  90% das chamadas em {p90} alvos; 99% em {i} alvos'); break

# ---- classificação das chamadas indiretas no código gml
kinds = collections.Counter(); slots = collections.Counter(); slot_vals = {}
prev = {}
for f in sorted(gml):
    o = off(f); last = []
    for ins in md.disasm(d[o:o + funcs[f] - f], base + f):
        if ins.id == 0: continue
        if ins.mnemonic == 'call' and ins.operands[0].type != X.X86_OP_IMM:
            op = ins.operands[0]
            if op.type == X.X86_OP_MEM and op.mem.base == X.X86_REG_RIP:
                kinds['[rip+slot]'] += 1; slots[ins.address + ins.size + op.mem.disp] += 1
            elif op.type == X.X86_OP_MEM:
                kinds[f'[reg+{op.mem.disp:#x}] (vtable/struct)' if op.mem.disp < 0x400 else '[reg+grande]'] += 1
            else:
                # registrador: ver se foi carregado de um slot global logo antes
                src = None
                for p_ in reversed(last[-6:]):
                    if p_.mnemonic in ('mov', 'lea') and p_.operands[0].type == X.X86_OP_REG and p_.operands[0].reg == op.reg:
                        m2 = p_.operands[1]
                        if m2.type == X.X86_OP_MEM and m2.mem.base == X.X86_REG_RIP:
                            src = p_.address + p_.size + m2.mem.disp
                        break
                if src: kinds['reg<-[rip+slot]'] += 1; slots[src] += 1
                else: kinds['reg (outro)'] += 1
        last.append(ins)
        if len(last) > 8: last.pop(0)
print('\nchamadas indiretas do gml por forma:')
for k, v in kinds.most_common(12): print(f'  {k:32s} {v}')
print(f'  slots globais distintos usados como alvo: {len(slots)}')
for s, v in slots.most_common(8):
    sec = next((n for n, va, vsz, rp, rs in secs if base + va <= s < base + va + vsz), '?')
    print(f'    {s:x} ({sec}) x{v}')
