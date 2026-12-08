#!/usr/bin/env python3
"""Triagem de pacotes de Nintendo Switch para ports (Python 3.8+, sem dependências).

Só lê. Não decifra nada: NCA cifrado é recusado. Os módulos (ExeFS: main, sdk, main.npdm)
precisam vir de um dump do console do próprio usuário (ver tools/switch/README.md).

  swpkg.py nsp   <arquivo.nsp> [--hash]     lista PFS0 e confere NCAs contra o .cnmt.xml
  swpkg.py exefs <pasta-exefs>              NPDM (título, pilha, serviços) + resumo de cada NSO
  swpkg.py nso   <arquivo-nso> [--imports] [--out pasta]
                                            cabeçalho, build-id, BSS, MOD0, imports por namespace;
                                            --out grava text/ro/data descomprimidos
  Todos aceitam --json.
"""

import argparse
import hashlib
import json
import os
import struct
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


# ---------------------------------------------------------------- PFS0 / NSP

def read_pfs0(path):
    with open(path, "rb") as f:
        head = f.read(16)
        if head[:4] != b"PFS0":
            raise SystemExit(f"{path}: não é PFS0 (magic {head[:4]!r})")
        count, strsize = struct.unpack_from("<II", head, 4)
        table = f.read(count * 24)
        strings = f.read(strsize) + b"\0"  # o \0 final pode faltar (Gunbrella NSZ)
        data_start = 16 + count * 24 + strsize
        files = []
        for i in range(count):
            off, size, name_off, _ = struct.unpack_from("<QQII", table, i * 24)
            name = strings[name_off:strings.index(b"\0", name_off)].decode("utf-8", "replace")
            files.append({"name": name, "offset": data_start + off, "size": size})
    return files


def sha256_range(path, offset, size, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(offset)
        left = size
        while left:
            b = f.read(min(chunk, left))
            if not b:
                break
            h.update(b)
            left -= len(b)
    return h.hexdigest()


def cmd_nsp(args):
    files = read_pfs0(args.file)
    out = {"file": str(args.file), "bytes": os.path.getsize(args.file), "files": files}
    xml_entry = next((f for f in files if f["name"].endswith(".cnmt.xml")), None)
    if xml_entry:
        with open(args.file, "rb") as f:
            f.seek(xml_entry["offset"])
            root = ET.fromstring(f.read(xml_entry["size"]))
        meta = {k: (root.findtext(k) or "") for k in
                ("Type", "Id", "Version", "RequiredDownloadSystemVersion", "RequiredSystemVersion")}
        meta["ApplicationId"] = (root.findtext("OriginalId") or root.findtext("ApplicationId")
                                 or root.findtext("PatchId") or "")
        meta["KeyGenerationMin"] = root.findtext("KeyGenerationMin") or ""
        out["cnmt"] = meta
        contents = []
        for c in root.findall("Content"):
            cid = c.findtext("Id")
            entry = {"type": c.findtext("Type"), "id": cid, "size": int(c.findtext("Size") or 0),
                     "hash": (c.findtext("Hash") or "").lower()}
            f = next((x for x in files if x["name"].startswith(cid)), None)
            entry["present"] = bool(f)
            if f:
                entry["size_ok"] = f["size"] == entry["size"]
                if args.hash:
                    entry["hash_ok"] = sha256_range(args.file, f["offset"], f["size"]) == entry["hash"]
            contents.append(entry)
        out["contents"] = contents
    if args.hash:
        out["sha256"] = sha256_range(args.file, 0, out["bytes"])
    # NCA do NSP é sempre cifrado no cabeçalho: só avisamos.
    out["note"] = ("NCAs são cifrados; esta ferramenta não decifra. Use o ExeFS de um dump do próprio console.")
    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return
    print(f"{out['file']}  {out['bytes']} bytes")
    for f in files:
        print(f"  {f['size']:>12}  {f['name']}")
    if "cnmt" in out:
        m = out["cnmt"]
        print(f"cnmt: {m['Type']} {m['Id']} v{m['Version']} (base {m['ApplicationId'] or 'ele mesmo'}), "
              f"sistema mín. {m['RequiredSystemVersion']}, geração de chave {m['KeyGenerationMin'] or '?'}")
        for c in out["contents"]:
            st = "ausente" if not c["present"] else ("tamanho ok" if c.get("size_ok") else "TAMANHO DIFERENTE")
            if "hash_ok" in c:
                st += ", sha256 ok" if c["hash_ok"] else ", SHA256 DIFERENTE"
            print(f"  {c['type']:<16} {c['id']}  {st}")
    if "sha256" in out:
        print(f"sha256 do NSP: {out['sha256']}")
    print(out["note"])


# ---------------------------------------------------------------- LZ4 / NSO

def lz4_block(src, size):
    dst = bytearray()
    i, n = 0, len(src)
    while i < n:
        tok = src[i]; i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255:
                    break
        dst += src[i:i + lit]; i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8); i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255:
                    break
        ml += 4
        start = len(dst) - off
        if off >= ml:
            dst += dst[start:start + ml]
        else:
            for k in range(ml):
                dst.append(dst[start + k])
    if len(dst) != size:
        raise ValueError(f"LZ4: {len(dst)} bytes, esperado {size}")
    return bytes(dst)


def parse_nso(path, want_segments=True):
    raw = Path(path).read_bytes()
    if raw[:4] != b"NSO0":
        if raw[:4] in (b"NCA3", b"NCA2") or raw[0x200:0x204] in (b"NCA3", b"NCA2"):
            raise SystemExit(f"{path}: é NCA, não NSO")
        raise SystemExit(f"{path}: não é NSO (magic {raw[:4]!r}); se veio de NCA, está cifrado")
    flags = struct.unpack_from("<I", raw, 0xC)[0]
    segs = {}
    for idx, (name, hoff, foff) in enumerate((("text", 0x10, 0x60), ("ro", 0x20, 0x64), ("data", 0x30, 0x68))):
        file_off, mem_off, size = struct.unpack_from("<III", raw, hoff)
        fsize = struct.unpack_from("<I", raw, foff)[0]
        segs[name] = {"file_off": file_off, "mem_off": mem_off, "size": size, "file_size": fsize,
                      "compressed": bool(flags & (1 << idx)), "zbic": bool(flags & 0x80),
                      "check_hash": bool(flags & (1 << (idx + 3))),
                      "hash": raw[0xA0 + 0x20 * idx:0xC0 + 0x20 * idx].hex()}
    bss = struct.unpack_from("<I", raw, 0x3C)[0]
    build_id = raw[0x40:0x60].hex()
    api_off, api_size, dynstr_off, dynstr_size, dynsym_off, dynsym_size = struct.unpack_from("<6I", raw, 0x88)
    info = {"file": str(path), "bytes": len(raw), "build_id": build_id.rstrip("0") or "0",
            "build_id_full": build_id, "bss": bss, "segments": segs,
            "dynstr": [dynstr_off, dynstr_size], "dynsym": [dynsym_off, dynsym_size]}
    data = {}
    if want_segments:
        for name, s in segs.items():
            blob = raw[s["file_off"]:s["file_off"] + s["file_size"]]
            if s["compressed"] and flags & 0x80:
                try:
                    import zbic
                except ImportError as exc:
                    raise SystemExit("NSO com ZBIC: instale zbic no ambiente Python usado para executar a ferramenta") from exc
                if not blob.startswith(b"ZBIC"):
                    raise ValueError(f"{path}: segmento {name} sem assinatura ZBIC")
                data[name] = zbic.decompress(blob)
                if len(data[name]) != s["size"]:
                    raise ValueError(f"{path}: tamanho inválido no segmento ZBIC {name}")
            else:
                data[name] = lz4_block(blob, s["size"]) if s["compressed"] else blob[:s["size"]]
            s["hash_ok"] = hashlib.sha256(data[name]).hexdigest() == s["hash"] if s["check_hash"] else None
        info["vm_size"] = segs["data"]["mem_off"] + segs["data"]["size"] + bss
        text = data["text"]
        mod0 = struct.unpack_from("<I", text, 4)[0]
        image = bytearray(info["vm_size"])
        for name, s in segs.items():
            image[s["mem_off"]:s["mem_off"] + len(data[name])] = data[name]
        if image[mod0:mod0 + 4] == b"MOD0":
            rel = struct.unpack_from("<6i", image, mod0 + 4)
            info["mod0"] = {"at": mod0, "dynamic": mod0 + rel[0], "bss_start": mod0 + rel[1],
                            "bss_end": mod0 + rel[2], "eh_frame_hdr": mod0 + rel[3]}
        ro = data["ro"]
        # Caminho do módulo costuma estar no início do .rodata (u32 0 + u32 len + texto).
        if len(ro) > 8:
            ln = struct.unpack_from("<I", ro, 4)[0]
            path = ro[8:8 + ln].split(b"\0")[0] if 0 < ln < 0x200 else b""
            if len(path) > 3 and all(32 <= c < 127 for c in path):   # nem todo NSO traz o caminho legível aqui
                info["module_path"] = path.decode("ascii")
        info["symbols"] = read_dynsym(ro, dynstr_off, dynstr_size, dynsym_off, dynsym_size)
        info["_segments"] = data
    return info


def read_dynsym(ro, stro, strs, symo, syms):
    if not syms or symo + syms > len(ro):
        return {"imports": [], "exports": []}
    strtab = ro[stro:stro + strs]
    imports, exports = [], []
    for i in range(syms // 24):
        st_name, info, other, shndx, value, size = struct.unpack_from("<IBBHQQ", ro, symo + i * 24)
        if not st_name:
            continue
        name = strtab[st_name:strtab.index(b"\0", st_name)].decode("utf-8", "replace")
        (imports if shndx == 0 else exports).append(name)
    return {"imports": imports, "exports": exports}


def namespace(sym, depth=2):
    """_ZN2nn2fs8MountRomEv -> nn::fs ; nvnBootstrapLoader -> nvn ; C -> (C)"""
    s = sym
    if s.startswith("_ZN"):
        i, parts = 3, []
        if i < len(s) and s[i] in "KVrL":
            i += 1
        while i < len(s) and s[i].isdigit() and len(parts) < depth:
            j = i
            while s[j].isdigit():
                j += 1
            ln = int(s[i:j])
            parts.append(s[j:j + ln]); i = j + ln
        return "::".join(parts) or "(C++)"
    if s.startswith("_Z"):
        return "(C++ global)"
    for p in ("nvn", "nn", "vk", "gl", "egl"):
        if s.startswith(p):
            return p
    return "(C/libc)"


def nso_summary(info, show_imports=False):
    segs = info["segments"]
    lines = [f"{info['file']}  build-id {info['build_id']}"]
    if info.get("module_path"):
        lines.append(f"  módulo: {info['module_path']}")
    for n in ("text", "ro", "data"):
        s = segs[n]
        hk = {True: "hash ok", False: "HASH DIFERENTE", None: "sem hash"}[s.get("hash_ok")]
        codec = ("zbic" if s["zbic"] else "lz4") if s["compressed"] else "cru"
        lines.append(f"  .{n:<4} mem 0x{s['mem_off']:08x} {s['size']/2**20:8.2f} MiB  ({codec}, {hk})")
    lines.append(f"  .bss            {info['bss']/2**20:8.2f} MiB   imagem total {info.get('vm_size', 0)/2**20:.1f} MiB")
    m = info.get("mod0")
    lines.append(f"  MOD0 em 0x{m['at']:x}: dynamic 0x{m['dynamic']:x}, bss 0x{m['bss_start']:x}-0x{m['bss_end']:x}"
                 if m else "  MOD0 não encontrado (rtld/sdk antigos ou NSO incomum)")
    sym = info.get("symbols", {})
    imp, exp = sym.get("imports", []), sym.get("exports", [])
    lines.append(f"  símbolos: {len(imp)} importados, {len(exp)} exportados")
    for ns, c in Counter(namespace(s) for s in imp).most_common(25):
        lines.append(f"    imp {c:5}  {ns}")
    if show_imports:
        lines += [f"      {s}" for s in sorted(imp)]
    return "\n".join(lines)


def public(info):
    return {k: v for k, v in info.items() if not k.startswith("_")}


def cmd_nso(args):
    info = parse_nso(args.file)
    if args.out:
        out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
        for n, b in info["_segments"].items():
            (out / f"{Path(args.file).name}.{n}.bin").write_bytes(b)
    if args.json:
        d = public(info)
        d["import_namespaces"] = Counter(namespace(s) for s in info["symbols"]["imports"])
        print(json.dumps(d, indent=2, ensure_ascii=False))
    else:
        print(nso_summary(info, args.imports))


# ---------------------------------------------------------------- NPDM / ExeFS

def parse_npdm(path):
    b = Path(path).read_bytes()
    if b[:4] != b"META":
        raise SystemExit(f"{path}: não é NPDM")
    flags, prio, core = b[0xC], b[0xE], b[0xF]
    stack = struct.unpack_from("<I", b, 0x1C)[0]
    name = b[0x20:0x30].split(b"\0")[0].decode("utf-8", "replace")
    aci_off, aci_size, acid_off, acid_size = struct.unpack_from("<IIII", b, 0x70)
    aci = b[aci_off:aci_off + aci_size]
    out = {"name": name, "is64": bool(flags & 1), "address_space": (flags >> 1) & 7,
           "main_thread_priority": prio, "default_core": core, "main_stack": stack}
    if aci[:4] == b"ACI0":
        out["program_id"] = f"{struct.unpack_from('<Q', aci, 0x10)[0]:016X}"
        sac_off, sac_size = struct.unpack_from("<II", aci, 0x28)
        sac = aci[sac_off:sac_off + sac_size]
        services, i = [], 0
        while i < len(sac):
            ctrl = sac[i]; ln = (ctrl & 7) + 1
            services.append(("+" if ctrl & 0x80 else "") + sac[i + 1:i + 1 + ln].decode("ascii", "replace"))
            i += 1 + ln
        out["services"] = services
    # Address space: 0=32b, 1=36b, 2=32b sem reserva, 3=39b
    return out


def cmd_exefs(args):
    d = Path(args.dir)
    res = {"dir": str(d)}
    npdm = d / "main.npdm"
    if npdm.exists():
        res["npdm"] = parse_npdm(npdm)
    mods = []
    for name in ("rtld", "main", "subsdk0", "subsdk1", "subsdk2", "subsdk3", "subsdk4",
                 "subsdk5", "subsdk6", "subsdk7", "subsdk8", "subsdk9", "sdk"):
        p = d / name
        if p.exists():
            mods.append(parse_nso(p))
    res["modules"] = mods
    if args.json:
        res["modules"] = [public(m) for m in mods]
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return
    if "npdm" in res:
        n = res["npdm"]
        print(f"NPDM: {n['name']} {n.get('program_id','?')} 64 bits={n['is64']} espaço de endereços={n['address_space']}"
              f" pilha principal={n['main_stack']//1024} KiB prio={n['main_thread_priority']} núcleo={n['default_core']}")
        if n.get("services"):
            print(f"  serviços ({len(n['services'])}): " + " ".join(n["services"]))
    total = 0
    for m in mods:
        print(nso_summary(m)); total += m.get("vm_size", 0)
    print(f"Imagem de todos os módulos (text+ro+data+bss): {total/2**20:.1f} MiB")
    # Quem resolve os imports do main? Exports do sdk/subsdk.
    exported = set()
    for m in mods:
        exported.update(m["symbols"]["exports"])
    for m in mods:
        miss = [s for s in m["symbols"]["imports"] if s not in exported]
        if miss:
            print(f"  {Path(m['file']).name}: {len(miss)} imports sem dono nos módulos (o host precisa fornecer)")
            for ns, c in Counter(namespace(s) for s in miss).most_common(15):
                print(f"    {c:5}  {ns}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("nsp"); p.add_argument("file"); p.add_argument("--hash", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_nsp)
    p = sub.add_parser("exefs"); p.add_argument("dir"); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_exefs)
    p = sub.add_parser("nso"); p.add_argument("file"); p.add_argument("--imports", action="store_true")
    p.add_argument("--out"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_nso)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
