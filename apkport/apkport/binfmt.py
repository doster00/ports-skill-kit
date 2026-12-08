"""Leitores binarios minimos (so stdlib): AndroidManifest (AXML), ELF e IFF do GameMaker."""
import re
import struct

# ---------------------------------------------------------------- AXML ------
RES_NAMES = {
    0x01010001: "label", 0x01010003: "name", 0x0101000C: "hasCode",
    0x0101001E: "screenOrientation", 0x01010024: "value",
    0x0101020C: "minSdkVersion", 0x0101021B: "versionCode",
    0x0101021C: "versionName", 0x01010270: "targetSdkVersion",
    0x01010281: "glEsVersion", 0x0101028E: "required",
    0x010104EA: "extractNativeLibs",
}
ORIENTATION = {0: "landscape", 1: "portrait", 5: "nosensor", 6: "sensorLandscape",
               7: "sensorPortrait", 11: "userLandscape", 12: "userPortrait",
               -1: "unspecified", 4: "sensor", 10: "fullSensor", 13: "fullUser"}


def _pool_strings(buf, off):
    _t, hsize, _size, nstr, _nsty, flags, sstart, _stys = struct.unpack_from("<HHIIIIII", buf, off)
    utf8 = bool(flags & 0x100)
    out = []
    for i in range(nstr):
        so = struct.unpack_from("<I", buf, off + hsize + 4 * i)[0]
        p = off + sstart + so
        try:
            if utf8:
                for _ in range(2):          # tamanho em chars, depois em bytes
                    n = buf[p]; p += 1
                    if n & 0x80:
                        n = ((n & 0x7F) << 8) | buf[p]; p += 1
                out.append(buf[p:p + n].decode("utf-8", "replace"))
            else:
                n = struct.unpack_from("<H", buf, p)[0]; p += 2
                if n & 0x8000:
                    n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", buf, p)[0]; p += 2
                out.append(buf[p:p + 2 * n].decode("utf-16-le", "replace"))
        except (IndexError, struct.error):
            out.append("")
    return out


def parse_axml(buf):
    """Devolve lista de (tag, {attr: valor}) do manifesto binario. [] se nao for AXML."""
    if len(buf) < 8 or struct.unpack_from("<H", buf, 0)[0] != 0x0003:
        return []
    strings, resmap, elems = [], [], []
    off = struct.unpack_from("<H", buf, 2)[0]
    while off + 8 <= len(buf):
        ctype, hsize, size = struct.unpack_from("<HHI", buf, off)
        if size < 8:
            break
        if ctype == 0x0001:
            strings = _pool_strings(buf, off)
        elif ctype == 0x0180:
            resmap = list(struct.unpack_from("<%dI" % ((size - hsize) // 4), buf, off + hsize))
        elif ctype == 0x0102:
            _ns, name, astart, asize, acount = struct.unpack_from("<IIHHH", buf, off + 16)
            attrs = {}
            for i in range(acount):
                a = off + 16 + astart + i * asize
                _ans, aname, raw, _sz, _r0, dtype, data = struct.unpack_from("<IIIHBBI", buf, a)
                key = strings[aname] if aname < len(strings) else ""
                if not key and aname < len(resmap):
                    key = RES_NAMES.get(resmap[aname], "res_%08x" % resmap[aname])
                elif aname < len(resmap) and resmap[aname] in RES_NAMES:
                    key = RES_NAMES[resmap[aname]]
                if dtype == 0x03:
                    val = strings[data] if data < len(strings) else ""
                elif dtype == 0x12:
                    val = bool(data)
                elif dtype in (0x10, 0x11):
                    val = data - (1 << 32) if data & 0x80000000 else data
                elif raw != 0xFFFFFFFF and raw < len(strings):
                    val = strings[raw]
                else:
                    val = data
                attrs[key] = val
            elems.append((strings[name] if name < len(strings) else "?", attrs))
        off += size
    return elems


def manifest_summary(buf):
    m = {"package": None, "version_code": None, "version_name": None,
         "min_sdk": None, "target_sdk": None, "label": None,
         "orientation": None, "gles_version": None, "native_activity": False,
         "meta_data": {}, "features_required": [], "permissions": [], "split": None, "parsed": False}
    elems = parse_axml(buf)
    if not elems:
        return m
    m["parsed"] = True
    for tag, a in elems:
        if tag == "manifest":
            m["package"] = a.get("package")
            m["version_code"] = a.get("versionCode")
            m["version_name"] = a.get("versionName")
            if isinstance(a.get("split"), str):
                m["split"] = a["split"]
        elif tag == "uses-permission" and isinstance(a.get("name"), str):
            m["permissions"].append(a["name"])
        elif tag == "uses-sdk":
            m["min_sdk"] = a.get("minSdkVersion")
            m["target_sdk"] = a.get("targetSdkVersion")
        elif tag == "application":
            if isinstance(a.get("label"), str):
                m["label"] = a["label"]
        elif tag == "activity":
            o = a.get("screenOrientation")
            if m["orientation"] is None and isinstance(o, int):
                m["orientation"] = ORIENTATION.get(o, str(o))
            if a.get("name") == "android.app.NativeActivity":
                m["native_activity"] = True
        elif tag == "uses-feature":
            g = a.get("glEsVersion")
            if isinstance(g, int) and g > 0:
                m["gles_version"] = "%d.%d" % (g >> 16, g & 0xFFFF)
            if a.get("name") and a.get("required", True):
                m["features_required"].append(a["name"])
        elif tag == "meta-data" and a.get("name"):
            m["meta_data"][str(a["name"])] = a.get("value")
    return m


# ----------------------------------------------------------------- ELF ------
MACHINES = {0xB7: "aarch64", 0x28: "arm", 0x3E: "x86_64", 0x03: "x86"}


def parse_elf(buf, want_symbols=True, max_syms=400000):
    """Resumo de um ELF: arquitetura, DT_NEEDED, simbolos importados/exportados de interesse."""
    info = {"elf": False}
    if buf[:4] != b"\x7fELF" or len(buf) < 64:
        return info
    is64 = buf[4] == 2
    info.update(elf=True, bits=64 if is64 else 32,
                machine=MACHINES.get(struct.unpack_from("<H", buf, 18)[0], "outro"),
                needed=[], undefined=[], exports_of_interest=[], jni_exports=0)
    try:
        if is64:
            shoff, = struct.unpack_from("<Q", buf, 0x28)
            shentsize, shnum = struct.unpack_from("<HH", buf, 0x3A)
        else:
            shoff, = struct.unpack_from("<I", buf, 0x20)
            shentsize, shnum = struct.unpack_from("<HH", buf, 0x2E)
        secs = []
        for i in range(shnum):
            o = shoff + i * shentsize
            if is64:
                _n, stype, _f, _a, soff, ssize, link, _i, _al, entsize = struct.unpack_from("<IIQQQQIIQQ", buf, o)
            else:
                _n, stype, _f, _a, soff, ssize, link, _i, _al, entsize = struct.unpack_from("<IIIIIIIIII", buf, o)
            secs.append((stype, soff, ssize, link, entsize))

        def cstr(tab, idx):
            s = tab[1] + idx
            e = buf.find(b"\0", s, tab[1] + tab[2])
            return buf[s:e].decode("latin-1") if e > 0 else ""

        for stype, soff, ssize, link, entsize in secs:
            if stype == 6 and link < len(secs):                      # SHT_DYNAMIC
                step = 16 if is64 else 8
                for p in range(soff, soff + ssize, step):
                    tag, val = struct.unpack_from("<qQ" if is64 else "<iI", buf, p)
                    if tag == 0:
                        break
                    if tag == 1:
                        info["needed"].append(cstr(secs[link], val))
                    elif tag == 14:
                        info["soname"] = cstr(secs[link], val)
            elif stype == 11 and want_symbols and link < len(secs):  # SHT_DYNSYM
                step = entsize or (24 if is64 else 16)
                for k, p in enumerate(range(soff, soff + ssize, step)):
                    if k > max_syms:
                        info["symbols_truncated"] = True
                        break
                    if is64:
                        nidx, _inf, _oth, shndx = struct.unpack_from("<IBBH", buf, p)
                    else:
                        nidx, _v, _s, _inf, _oth, shndx = struct.unpack_from("<IIIBBH", buf, p)
                    if not nidx:
                        continue
                    name = cstr(secs[link], nidx)
                    if shndx == 0:
                        info["undefined"].append(name)
                    elif name.startswith("Java_"):
                        info["jni_exports"] += 1
                    elif name in ("android_main", "ANativeActivity_onCreate", "JNI_OnLoad",
                                  "SDL_main", "main", "il2cpp_init", "mono_jit_init"):
                        info["exports_of_interest"].append(name)
    except (struct.error, IndexError):
        info["parse_error"] = True
    return info


def max_glibc(buf):
    vs = [tuple(int(x) for x in m.group(1).split(b"."))
          for m in re.finditer(rb"GLIBC_(\d+\.\d+(?:\.\d+)?)", buf)]
    return ".".join(map(str, max(vs))) if vs else None


# ------------------------------------------------- GameMaker game.droid ----
def gamemaker_chunks(stream):
    """Le os cabecalhos FORM do game.droid/data.win. Devolve {nome: tamanho}."""
    head = stream.read(8)
    if len(head) < 8 or head[:4] != b"FORM":
        return {}
    total = struct.unpack("<I", head[4:])[0]
    chunks, pos = {}, 0
    while pos + 8 <= total:
        h = stream.read(8)
        if len(h) < 8:
            break
        size = struct.unpack("<I", h[4:])[0]
        chunks[h[:4].decode("latin-1")] = size
        if h[:4] in (b"EXTN", b"GEN8") and size < (1 << 20):
            chunks["_" + h[:4].decode()] = stream.read(size)
        else:
            _skip(stream, size)
        pos += 8 + size
    return chunks


def _skip(stream, n):
    try:
        stream.seek(n, 1)
    except Exception:
        while n > 0:
            got = stream.read(min(n, 1 << 20))
            if not got:
                break
            n -= len(got)


UNITY_VER = re.compile(rb"((?:20[12]\d|6000|5)\.\d\.\d{1,3}[abfp]\d{1,3})")
