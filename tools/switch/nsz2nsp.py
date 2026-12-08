#!/usr/bin/env python3
"""NSZ -> NSP (descomprime NCZ em NCA), sem chaves.

Formato NCZ (nsz): os primeiros 0x4000 bytes são o NCA original (cabeçalho cifrado, intocado); em 0x4000 vem
"NCZSECTN" + tabela de seções (offset, tamanho, tipo de cifra, chave AES e contador CTR de cada seção) e, depois,
os dados das seções JÁ DECIFRADOS, comprimidos em zstd (fluxo único ou "NCZBLOCK"). Para refazer o NCA basta
descomprimir e recifrar cada seção com a chave/contador que o próprio NCZ guarda. Nenhuma chave do console é usada aqui;
o NSP resultante continua cifrado e segue para o extrator com as chaves do usuário.

Uso (Python 3.14+ por compression.zstd; precisa de `cryptography`):
  python3 -I nsz2nsp.py <entrada.nsz> <saida.nsp>
Confira o resultado com: swpkg.py nsp <saida.nsp> --hash  (SHA-256 de cada NCA contra o .cnmt.xml)
Saída = dados do jogo: nunca distribuir.
"""

import struct
import sys
from compression import zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

CHUNK = 1 << 22  # múltiplo de 16


def read_pfs0(f):
    head = f.read(16)
    if head[:4] != b"PFS0":
        raise SystemExit("não é PFS0")
    count, strsize = struct.unpack_from("<II", head, 4)
    table = f.read(count * 24)
    # Alguns empacotadores (Gunbrella NSZ) não deixam o \0 final dentro de strsize.
    strings = f.read(strsize) + b"\0"
    base = 16 + count * 24 + strsize
    out = []
    for i in range(count):
        off, size, noff, _ = struct.unpack_from("<QQII", table, i * 24)
        name = strings[noff:strings.index(b"\0", noff)].decode()
        out.append((name, base + off, size))
    return out


class Sections:
    def __init__(self, secs):
        self.secs = secs  # (offset, size, ctype, key, ctr)

    def encrypt(self, pos, data):
        """data em texto claro na posição absoluta pos do NCA -> bytes como no NCA."""
        out = bytearray(data)
        end = pos + len(data)
        for off, size, ctype, key, ctr in self.secs:
            if ctype not in (3, 4):  # 1 = sem cifra; 3 = CTR; 4 = BKTR (CTR, como faz o nsz)
                continue
            a, b = max(pos, off), min(end, off + size)
            if a >= b:
                continue
            a0 = a & ~15
            iv = ctr[:8] + (a0 >> 4).to_bytes(8, "big")
            enc = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()
            pad = a - a0
            ks_in = bytes(pad) + bytes(out[a - pos:b - pos])
            res = enc.update(ks_in) + enc.finalize()
            out[a - pos:b - pos] = res[pad:]
        return bytes(out)


def ncz_to_nca(src, off, size, dst):
    """Escreve o NCA em dst (arquivo aberto) e devolve o tamanho."""
    src.seek(off)
    dst.write(src.read(0x4000))
    hdr = src.read(16)
    if hdr[:8] != b"NCZSECTN":
        raise SystemExit("NCZ sem NCZSECTN")
    (n,) = struct.unpack_from("<Q", hdr, 8)
    secs = []
    for _ in range(n):
        s = src.read(0x40)
        o, sz, ct, _pad = struct.unpack_from("<QQQQ", s, 0)
        secs.append((o, sz, ct, s[0x20:0x30], s[0x30:0x40]))
    sec = Sections(secs)
    pos = 0x4000
    end_in = off + size
    peek = src.read(8)
    if peek == b"NCZBLOCK":
        ver, typ, _u, exp, nblk, dsize = struct.unpack("<BBBBIQ", src.read(16))
        bsz = 1 << exp
        sizes = struct.unpack(f"<{nblk}I", src.read(4 * nblk))
        remaining = dsize
        for cs in sizes:
            blk = src.read(cs)
            want = min(bsz, remaining)
            data = blk if cs >= want else zstd.decompress(blk)
            if len(data) != want:
                raise SystemExit(f"bloco com {len(data)} bytes, esperado {want}")
            dst.write(sec.encrypt(pos, data))
            pos += want
            remaining -= want
    else:
        src.seek(-8, 1)
        d = zstd.ZstdDecompressor()
        buf = b""
        while src.tell() < end_in or buf:
            if src.tell() < end_in and not d.eof:
                raw = src.read(min(CHUNK, end_in - src.tell()))
                buf += d.decompress(raw)
            k = len(buf) if (src.tell() >= end_in or d.eof) else (len(buf) & ~15)
            if k == 0 and src.tell() < end_in:
                continue
            dst.write(sec.encrypt(pos, buf[:k]))
            pos += k
            buf = buf[k:]
            if src.tell() >= end_in or d.eof:
                if buf:
                    dst.write(sec.encrypt(pos, buf))
                    pos += len(buf)
                    buf = b""
                break
    return pos


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    inp, outp = sys.argv[1], sys.argv[2]
    with open(inp, "rb") as src:
        files = read_pfs0(src)
        names = [n[:-4] + ".nca" if n.endswith(".ncz") else n for n, _, _ in files]
        strtab = b"".join(n.encode() + b"\0" for n in names)
        hdr_len = 16 + 24 * len(files) + len(strtab)
        strtab += bytes((-hdr_len) % 0x20)
        hdr_len = 16 + 24 * len(files) + len(strtab)
        with open(outp, "w+b") as dst:
            dst.write(bytes(hdr_len))  # cabeçalho reescrito no fim
            entries, noff = [], 0
            for (name, off, size), new in zip(files, names):
                start = dst.tell()
                if name.endswith(".ncz"):
                    total = ncz_to_nca(src, off, size, dst)
                    print(f"{name} -> {new}: {total} bytes", flush=True)
                else:
                    src.seek(off)
                    left = size
                    while left:
                        b = src.read(min(CHUNK, left))
                        dst.write(b)
                        left -= len(b)
                    total = size
                entries.append((start - hdr_len, total, noff))
                noff += len(new.encode()) + 1
            dst.seek(0)
            dst.write(b"PFS0" + struct.pack("<III", len(files), len(strtab), 0))
            for o, s, n in entries:
                dst.write(struct.pack("<QQII", o, s, n, 0))
            dst.write(strtab)


if __name__ == "__main__":
    main()
