#!/usr/bin/env python3
"""Gera o catálogo de shaders GLSL ES 3.20 do carregador NextOS/T2 a partir dos .NVN (saída do GLSLC do NVN)
que guardam o fonte original no bloco de depuração (#MSDB SOURCE_FILE/INCLUDED_FILE).

Ideia (vale para qualquer jogo Switch com .NVN/.bnsh compilados com depuração):
  1. o .NVN traz controle (0x850 B no SDK 8.x) + código Maxwell; a identidade em tempo de execução é
     sha256(código) + sha256(controle), o mesmo contrato do nvn_megaman_shader_match do T2;
  2. o fonte do jogo já é GLSL (430 no NVN) com macros de plataforma num include (aqui Include_Switch.console):
     basta trocar esse include por um equivalente GLSL ES, pré-processar (cpp) e validar (glslangValidator);
  3. locais de atributo e samplers usados vêm do #var do assembly NVvp/NVfp (o GLSLC escolhe ATTRn por conta
     própria; o motor do jogo usa a reflexão, então o host tem de repetir os mesmos locais).

Uso (no Windows; chama cpp/glslangValidator no WSL):
  python -I nvn_glslc_to_gles.py <pasta .NVN> <include de plataforma GLES> <nome do include original>
        <saída: nvn_shader_sources.h> [--fixups arquivo.py] [--work pasta]
Gera também <work>/<programa>.vert|.frag para conferência e <work>/report.json."""
import argparse, glob, hashlib, json, os, re, struct, subprocess, sys

MSDB = re.compile(rb'#MSDB: \(([^:()]+):(\d+):(\d+):(SOURCE_FILE|INCLUDED_FILE)\)"')
CONTROL_MAGIC = 0x98761234
GLSLC_MAGIC = 0x19866891


def cstring(d, i):
    out = bytearray()
    while i < len(d):
        c = d[i]
        if c == 0x22: return bytes(out)
        if c == 0x5c:
            e = d[i + 1]; i += 2
            out += {0x6e: b'\n', 0x72: b'', 0x74: b'\t', 0x22: b'"', 0x5c: b'\\'}.get(e, bytes([0x5c, e])); continue
        out.append(c); i += 1
    raise ValueError('string sem fim')


def glslc_gpu_code(d):
    """Controle e código da seção GPU_CODE do contêiner GLSLC (medido no SDK 8.2: cabeçalho de seção a 0x90,
    deslocamentos relativos ao início da seção em +0x30..+0x3c: controle, tamanho do controle, tamanho do código,
    deslocamento do código)."""
    if struct.unpack_from('<I', d, 0)[0] != GLSLC_MAGIC: return None
    sec_size, sec_off = struct.unpack_from('<2I', d, 0x90)
    ctl_rel, ctl_size, code_size, code_rel = struct.unpack_from('<4I', d, 0xc0)
    ctl = d[sec_off + ctl_rel: sec_off + ctl_rel + ctl_size]
    code = d[sec_off + code_rel: sec_off + code_rel + code_size]
    if struct.unpack_from('<I', ctl, 0)[0] != CONTROL_MAGIC: raise ValueError('controle sem magic')
    if struct.unpack_from('<I', ctl, 0x20)[0] != ctl_size: raise ValueError('tamanho do controle diverge')
    if struct.unpack_from('<I', ctl, 0x704)[0] != code_size: raise ValueError('tamanho do código diverge')
    return ctl, code


def nvasm(d):
    for m in re.finditer(rb'!!NV(vp|fp)5\.0[\x20-\x7e\t\n\r]*', d):
        return m.group(1).decode(), m.group().decode()
    return None, ''


def parse_vars(asm):
    attrs, samplers = [], []
    for l in asm.splitlines():
        m = re.match(r'#var (\w+) (\w+) : \$vin\.ATTR(\d+) : ATTR\d+ : -1 : (\d)', l)
        if m and m.group(4) == '1': attrs.append((m.group(2), int(m.group(3)), m.group(1)))
        m = re.match(r'#var ulong (\w+) : BUFFER\[14\]\[(\d+)\] : buffer\[14\]\[\d+\] : -1 : (\d)', l)
        if m and m.group(3) == '1': samplers.append((m.group(1), int(m.group(2))))
    return attrs, samplers


def sources(d):
    main, incs = None, {}
    for m in MSDB.finditer(d):
        text = cstring(d, m.end()).decode('latin-1')
        if m.group(4) == b'SOURCE_FILE': main = text
        else: incs[m.group(1).decode()] = text
    return main, incs


def inline(text, incs, platform_name, platform_text, seen=()):
    def rep(m):
        name = m.group(1)
        if name == platform_name: return platform_text
        if name in incs and name not in seen: return inline(incs[name], incs, platform_name, platform_text, seen + (name,))
        return '// include ausente: ' + name   # só aparece em ramos de outras plataformas
    return re.sub(r'^[ \t]*#[ \t]*include[ \t]+"([^"]+)"[ \t]*$', rep, text, flags=re.M)


WORK = None


def wsl(script):
    """Roda o script no WSL a partir de um arquivo .sh com LF (o wsl.exe repassa a linha a outro shell e
    expandiria $variáveis de um bash -c em linha: armadilha registrada em entries/armadilhas-windows-wsl.md)."""
    path = os.path.join(WORK, '_wsl.sh')
    open(path, 'w', newline='\n').write('#!/bin/bash\n' + script + '\n')
    return subprocess.run(['wsl.exe', '-d', 'Ubuntu-26.04', 'bash', winpath_to_wsl(path)], capture_output=True,
                          text=True, env=dict(os.environ, MSYS_NO_PATHCONV='1'))


def winpath_to_wsl(p):
    p = os.path.abspath(p).replace('\\', '/')
    return '/mnt/' + p[0].lower() + p[2:]


def c_string(text):
    out = []
    for line in text.split('\n'):
        out.append('"' + line.replace('\\', '\\\\').replace('"', '\\"') + '\\n"')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('programs'); ap.add_argument('platform'); ap.add_argument('platform_name'); ap.add_argument('out')
    ap.add_argument('--fixups'); ap.add_argument('--work', default=None)
    a = ap.parse_args()
    global WORK
    work = WORK = os.path.abspath(a.work or os.path.join(os.path.dirname(os.path.abspath(a.out)), 'gles-work'))
    os.makedirs(os.path.join(work, 'pre'), exist_ok=True); os.makedirs(os.path.join(work, 'out'), exist_ok=True)
    platform_text = open(a.platform, encoding='utf-8').read()
    fix = {'FIXUPS': []}
    if a.fixups: exec(open(a.fixups, encoding='utf-8').read(), fix)
    progs = []
    for f in sorted(glob.glob(os.path.join(a.programs, '*.[Nn][Vv][Nn]'))):
        d = open(f, 'rb').read(); name = os.path.splitext(os.path.basename(f))[0]
        main_src, incs = sources(d)
        gc = glslc_gpu_code(d)
        if not main_src or not gc:
            progs.append({'name': name, 'skipped': 'sem fonte embutido' if gc else 'contêiner cifrado/desconhecido'}); continue
        kind, asm = nvasm(d)
        stage = 0 if kind == 'vp' else 1
        attrs, samplers = parse_vars(asm)
        pre = ('#define NVN_STAGE_VERTEX 1\n' if stage == 0 else '#define NVN_STAGE_FRAGMENT 1\n') + \
              inline(main_src, incs, a.platform_name, platform_text)
        open(os.path.join(work, 'pre', name + '.glsl'), 'w', newline='\n').write(pre)
        ctl, code = gc
        progs.append({'name': name, 'stage': stage, 'attrs': attrs, 'samplers': samplers,
                      'control_size': len(ctl), 'code_size': len(code),
                      'control_hash': hashlib.sha256(ctl).hexdigest(), 'code_hash': hashlib.sha256(code).hexdigest()})
    # cpp em lote no WSL (sem includes do sistema, sem macros pré-definidas, sem marcas de linha)
    w = winpath_to_wsl(work)
    r = wsl(f'cd "{w}" && for f in pre/*.glsl; do cpp -P -undef -nostdinc -x c "$f" -o "out/$(basename "$f")" 2>>cpp.err || echo "CPP_FAIL $f"; done')
    if 'CPP_FAIL' in r.stdout: sys.exit(r.stdout + open(os.path.join(work, 'cpp.err')).read())
    for p in progs:
        if 'skipped' in p: continue
        body = open(os.path.join(work, 'out', p['name'] + '.glsl')).read()
        body = re.sub(r'void\s+main\s*\(\s*\)\s*\{', 'void main() {', body)
        body = '\n'.join(l.rstrip() for l in body.split('\n') if l.strip())
        for old, new in fix['FIXUPS']:
            body = re.sub(old, new, body)
        text = '#version 320 es\nprecision highp float;\nprecision highp int;\n' + body + '\n'
        p['gles'] = text
        open(os.path.join(work, p['name'] + ('.vert' if p['stage'] == 0 else '.frag')), 'w', newline='\n').write(text)
    # validação: cada estágio sozinho e cada par VS/PS de mesma permutação ligado (-l)
    r = wsl(f'cd "{w}" && for f in *.vert *.frag; do glslangValidator "$f" >/dev/null || echo "GLSL_FAIL $f"; done; '
            f'for v in *VS*.vert; do f=$(echo "$v" | sed "s/VS/PS/;s/\\.vert$/.frag/"); [ -f "$f" ] && '
            f'{{ glslangValidator -l "$v" "$f" >/dev/null || echo "LINK_FAIL $v $f"; }}; done; true')
    fails = [l for l in r.stdout.splitlines() if 'FAIL' in l]
    for l in fails[:6]:
        fn = l.split()[1]
        print(l); print(wsl(f'cd "{w}" && glslangValidator {" ".join(l.split()[1:])} | head -12').stdout)
    # cabeçalho no contrato do T2 (shaders_stub/nvn_shader_sources.h)
    ok = [p for p in progs if 'gles' in p]
    h = ['/* GERADO por nvn_glslc_to_gles.py (tools/switch-nvn). Não editar à mão.',
         ' * Fonte: o próprio fonte GLSL do jogo embutido nos .NVN (#MSDB), com o include de plataforma trocado por',
         ' * ' + os.path.basename(a.platform) + '. Identidade: sha256 de código e controle (0x850). */',
         '#include <stddef.h>', '#include <stdint.h>', '#define ZERO_ZX_SHADER_PACKAGES 1', '#define ZERO_SHADER_VARYING_SLOTS 8',
         '#ifndef MOMO_SHADERS', '#define MOMO_SHADERS 1', '#endif', '#define TL2_SHADER_CATALOGUE 1',
         f'#define TL2_SHADER_COUNT {len(ok) + 1}',
         'static const struct {const char *original,*gles;unsigned stage;} nvn_shader_sources[]={',
         '{"(reservado)",NULL,1},']
    for p in ok: h.append('{"' + p['name'] + '",\n' + c_string(p['gles']) + ',' + str(p['stage']) + '},')
    h += ['};',
          'struct mm_shader_uniform {const char *name;unsigned stage,binding,offset,size,components,word_boolean,word_int,word_array;};',
          'struct mm_shader_sampler {const char *name;unsigned stage,binding,offset,size_query,texel_fetch_bits,cpu_view;};',
          'struct mm_shader_attribute {const char *name;unsigned location,kind;};',
          'struct mm_shader_binding {',
          ' const char *sha256,*error;unsigned control_size,code_size;',
          ' unsigned uniform_count,sampler_count,attribute_count,color_write_mask,requires_fragment_highp,requires_fragment_mediump,wave_contract;',
          ' unsigned varying_read_masks[8],varying_write_masks[8];',
          ' uint8_t code_hash[32],control_hash[32];',
          ' struct mm_shader_uniform uniforms[64];struct mm_shader_sampler samplers[8];struct mm_shader_attribute attributes[16];',
          '};',
          'static const struct mm_shader_binding nvn_megaman_shader_bindings[]={',
          '{.sha256="0",.error="reservado",.code_size=0,.control_size=0},']
    hx = lambda s: '{' + ','.join('0x' + s[i:i + 2] for i in range(0, 64, 2)) + '}'
    for p in ok:
        sm = ','.join(f'{{.name="{n}",.stage=1,.binding=14,.offset={o}}}' for n, o in p['samplers'])
        at = ','.join(f'{{.name="{n}",.location={l},.kind=0}}' for n, l, t in p['attrs'])
        h.append(f'{{.sha256="{p["code_hash"]}",.error=NULL,.control_size={p["control_size"]},.code_size={p["code_size"]},'
                 f'.uniform_count=0,.sampler_count={len(p["samplers"])},.attribute_count={len(p["attrs"])},.color_write_mask=15,'
                 f'.code_hash={hx(p["code_hash"])},.control_hash={hx(p["control_hash"])},'
                 f'.samplers={{{sm}}},.attributes={{{at}}}}}, /* {p["name"]} */')
    h.append('};')
    open(a.out, 'w', newline='\n').write('\n'.join(h) + '\n')
    rep = {'programas': len(progs), 'gerados': len(ok), 'falhas_glsl': fails,
           'pulados': {p['name']: p['skipped'] for p in progs if 'skipped' in p},
           'maior_fonte': max((len(p['gles']), p['name']) for p in ok) if ok else None,
           'indices': {i + 1: p['name'] for i, p in enumerate(ok)}}
    json.dump(rep, open(os.path.join(work, 'report.json'), 'w'), indent=1)
    print(f"{len(ok)} gerados, {len(fails)} falhas de validação, pulados: {len(rep['pulados'])}; maior fonte {rep['maior_fonte']}")
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
