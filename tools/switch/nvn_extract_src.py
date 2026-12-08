#!/usr/bin/env python3
"""Extrai de cada .NVN (GLSLC do NVN, SDK 8.x) o que o compilador deixou em texto:
  - o fonte original do shader e os includes (#MSDB ... SOURCE_FILE / INCLUDED_FILE), com as #define da permutação;
  - o assembly NV_gpu_program5 (!!NVvp5.0 / !!NVfp5.0) com o mapa de uniforms (#var nome : buffer[b][offset]);
  - o disassembly Maxwell (!!SPA).
Serve a qualquer jogo Switch cujos .NVN/.bnsh tenham sido compilados com informação de depuração.

Uso: python -I nvn_extract_src.py <pasta com .NVN> <pasta de saída>
Saída por programa: <nome>.src (fonte), <nome>.nvasm (NVvp/NVfp), <nome>.spa; includes/<arquivo>; index.json."""
import re, glob, os, sys, json

MSDB = re.compile(rb'#MSDB: \(([^:()]+):(\d+):(\d+):(SOURCE_FILE|INCLUDED_FILE)\)"')


def cstring(d, i):
    """Lê uma string entre aspas com escapes C a partir de d[i] (logo após a aspa de abertura)."""
    out = bytearray(); n = len(d)
    while i < n:
        c = d[i]
        if c == 0x22: return bytes(out), i + 1
        if c == 0x5c and i + 1 < n:
            e = d[i + 1]; i += 2
            out += {0x6e: b'\n', 0x72: b'\r', 0x74: b'\t', 0x22: b'"', 0x5c: b'\\', 0x30: b'\0'}.get(e, bytes([0x5c, e]))
            continue
        out.append(c); i += 1
    raise ValueError('string sem fim')


def texts(d):
    return [m for m in re.finditer(rb'[\x20-\x7e\t\n\r]{6,}', d)]


def program_text(d, magic):
    for m in texts(d):
        s = m.group()
        k = s.find(magic)
        if k >= 0:
            s = s[k:]; e = s.find(b'\nEND')
            return s[:e + 4].decode() if e >= 0 else s.decode()
    return None


def main(src, dst):
    os.makedirs(os.path.join(dst, 'includes'), exist_ok=True)
    index = {}
    for f in sorted(glob.glob(os.path.join(src, '*.[Nn][Vv][Nn]'))):
        d = open(f, 'rb').read(); name = os.path.splitext(os.path.basename(f))[0]
        entry = {'file': os.path.basename(f), 'size': len(d), 'includes': []}
        for m in MSDB.finditer(d):
            body, _ = cstring(d, m.end())
            text = body.decode('latin-1').replace('\r\n', '\n')
            if m.group(4) == b'SOURCE_FILE':
                open(os.path.join(dst, name + '.src'), 'w', newline='\n').write(text)
                entry['source'] = name + '.src'
            else:
                # o nome do include vem antes, em #MSDB: (...:INCLUDED_FILE) com o caminho; usamos o rótulo do MSDB
                label = m.group(1).decode()
                path = os.path.join(dst, 'includes', label + '.inc')
                if not os.path.exists(path): open(path, 'w', newline='\n').write(text)
                entry['includes'].append(label)
        for magic, ext in ((b'!!NVvp5.0', 'nvasm'), (b'!!NVfp5.0', 'nvasm'), (b'!!SPA', 'spa')):
            t = program_text(d, magic)
            if t:
                open(os.path.join(dst, name + '.' + ext), 'w', newline='\n').write(t)
                entry[ext] = magic.decode()
        index[name] = entry
    json.dump(index, open(os.path.join(dst, 'index.json'), 'w'), indent=1)
    print(len(index), 'programas;', sum('source' in e for e in index.values()), 'com fonte;',
          sum('nvasm' in e for e in index.values()), 'com NVasm;', sum('spa' in e for e in index.values()), 'com SPA')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
