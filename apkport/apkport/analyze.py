"""Inventario somente-leitura de um APK / XAPK / APKS / pasta de splits."""
import hashlib
import os
import re
import shutil
import tempfile
import zipfile

from . import binfmt

ABIS = ("arm64-v8a", "armeabi-v7a", "armeabi", "x86_64", "x86")
MIDDLEWARE = [
    (r"libfmod(studio|ex|L)?\.so$", "fmod", "FMOD: manter os .so ARM do APK ao lado do player"),
    (r"libAkSoundEngine\.so$", "wwise", "Wwise: audio pode ficar mudo/precisar de backend proprio"),
    (r"libcri_ware_unity\.so$", "criware", "CRIWARE: video/audio proprietario, costuma exigir shim"),
    (r"libpairipcore\.so$", "pairip", "Protecao pairip (Google Play): o codigo e verificado/criptografado; loaders nativos costumam falhar"),
    (r"lib_burst_generated\.so$", "burst", "Burst: plugin nativo ARM, carregado normalmente"),
    (r"libsteam_api\.so$", "steam", "Steamworks: precisa de stub"),
    (r"libswappy|libgamesdk", "swappy", "Android Frame Pacing"),
    (r"libvulkan|libVkLayer", "vulkan-layers", "Camadas Vulkan embutidas (o alvo e GLES)"),
    (r"libbugsnag|libcrashlytics|libsentry", "crash-reporter", "Coletor de crash: pode ser ignorado/stubado"),
]
DEX_MARKERS = [
    (b"com/google/android/gms", "play-services"),
    (b"com/android/billingclient", "play-billing"),
    (b"com/google/firebase", "firebase"),
    (b"com/google/android/play/core", "play-core/asset-delivery"),
    (b"com/pairip/licensecheck", "pairip-licensecheck"),
    (b"com/pairip", "pairip"),
    (b"com/unity3d/ads", "unity-ads"),
    (b"com/google/android/vending/licensing", "play-licensing(LVL)"),
    (b"AntiPiracy", "anti-piracy"),
]
# Indicadores de repack de terceiros (do portgen): sao so avisos, para saber a origem durante o teste.
REPACK_LIBS = {
    "libAPKVISION.so": "repack de terceiros (APKVISION)",
    "libstub.so": "possivel repack de terceiros (libstub)",
}
REPACK_NAME = re.compile(r"(?i)(^|[-_.])(mod|mods|modded|cracked|apkvision)([-_.]|$)")
# Familias de runtime (trilhas do NextOS): o que o jogo precisa para rodar, alem do nome da engine.
RUNTIME_FAMILY = {
    "unity": "unity", "gamemaker": "gamemaker", "godot": "godot", "love": "love",
    "xamarin-monogame": "mono-android", "renpy": "renpy", "haxe-lime": "haxe-lime",
    "cocos2dx": "cocos2d-x", "native-activity": "native-android", "native-jni": "native-android",
    "sdl": "native-android", "unreal": "native-android", "defold": "native-android", "solar2d": "native-android",
}


class ApkSet:
    """Visao unificada de um ou mais APKs (base + splits) e OBBs."""

    def __init__(self, path):
        self.path = os.path.abspath(path)
        self.tmp = None
        self.apks, self.obbs, self.notes = [], [], []
        low = path.lower()
        if os.path.isdir(path):
            self._scan_dir(path)
        elif low.endswith((".xapk", ".apks", ".apkm", ".zip")):
            self.tmp = tempfile.mkdtemp(prefix="apkport-")
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    if n.lower().endswith((".apk", ".obb")) and ".." not in n:
                        z.extract(n, self.tmp)
            self._scan_dir(self.tmp)
        elif low.endswith(".apk"):
            self.apks.append(path)
            d = os.path.dirname(self.path)
            self.obbs = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".obb")]
        else:
            raise ValueError("entrada nao suportada (use .apk, .xapk, .apks, .zip ou pasta): " + path)
        if not self.apks:
            raise ValueError("nenhum .apk encontrado em " + path)
        self._keep_one_package()
        self.zips = [zipfile.ZipFile(a) for a in self.apks]
        self.index = {}
        for zi, z in enumerate(self.zips):
            for info in z.infolist():
                self.index.setdefault(info.filename, (zi, info))
        self.base = next((z for z in self.zips if "AndroidManifest.xml" in z.namelist()
                          and any(n.startswith("classes") or n.startswith("assets/") for n in z.namelist())),
                         self.zips[0])

    def _keep_one_package(self):
        """Numa pasta com APKs de jogos diferentes, fica com o pacote do APK base (sem split)."""
        info = []
        for a in self.apks:
            try:
                with zipfile.ZipFile(a) as z:
                    m = binfmt.manifest_summary(z.read("AndroidManifest.xml"))
            except (OSError, KeyError, zipfile.BadZipFile, ValueError, IndexError) as e:
                self.notes.append("%s ignorado (%s)" % (os.path.basename(a), e.__class__.__name__))
                continue
            info.append((a, m.get("package"), m.get("split")))
        bases = [p for _a, p, sp in info if p and not sp]
        pkgs = [p for _a, p, _sp in info if p]
        if not pkgs:
            self.apks = [a for a, _p, _sp in info] or self.apks
            return
        main = bases[0] if bases else max(set(pkgs), key=pkgs.count)
        keep = []
        for a, p, _sp in info:
            if p == main:
                keep.append(a)
            else:
                self.notes.append("%s ignorado (pacote %s, nao %s)" % (os.path.basename(a), p, main))
        self.apks = keep or self.apks

    def _scan_dir(self, d):
        for root, _dirs, files in os.walk(d):
            for f in sorted(files):
                p = os.path.join(root, f)
                if f.lower().endswith(".apk"):
                    self.apks.append(p)
                elif f.lower().endswith(".obb"):
                    self.obbs.append(p)
        self.apks.sort(key=lambda p: (0 if os.path.basename(p).lower() in ("base.apk",) else 1, -os.path.getsize(p)))

    def names(self):
        return self.index.keys()

    def read(self, name, limit=None):
        zi, info = self.index[name]
        with self.zips[zi].open(info) as f:
            return f.read(limit) if limit else f.read()

    def open(self, name):
        zi, info = self.index[name]
        return self.zips[zi].open(info)

    def size(self, name):
        return self.index[name][1].file_size

    def close(self):
        for z in self.zips:
            z.close()
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


IDENTITY_LIBS = ("libil2cpp.so", "libunity.so", "libmain.so", "libyoyo.so", "libgodot_android.so",
                 "liblove.so", "libmonosgen-2.0.so", "libmono.so")


def _identity(s, manifest, libs):
    """Identidade do jogo pelo conteudo (ideia do NXExtract): pacote, versao e hash das libs e dados
    principais. Nao depende do nome do arquivo nem da assinatura do APK."""
    def sha(name):
        h = hashlib.sha256()
        with s.open(name) as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest()

    key = {}
    for l in libs:
        if os.path.basename(l) in IDENTITY_LIBS:
            key[l] = sha(l)
    for n in ("assets/bin/Data/Managed/Metadata/global-metadata.dat", "assets/game.droid", "assets/game.love"):
        if n in s.index:
            key[n] = sha(n)
    return {"package": manifest.get("package"), "version_code": manifest.get("version_code"),
            "version_name": manifest.get("version_name"), "files": key}


def _unity_version_from_lib(blob):
    """Versao do Unity gravada no libunity.so (do portgen): a maior versao final (f) encontrada."""
    found = [m.decode() for m in re.findall(rb"(?<![0-9.])((?:20[12]\d|6000)\.\d+\.\d+[abfp]\d+)", blob)]
    pool = [v for v in found if re.search(r"f\d+$", v)] or found
    return max(pool, key=lambda v: [int(x) for x in re.findall(r"\d+", v)]) if pool else None


def _unity_info(s, libs):
    u = {"backend": None, "version": None, "version_source": None, "il2cpp_metadata": None,
         "metadata_version": None, "load_libs": []}
    names = set(os.path.basename(l) for l in libs)
    all_libs = set(os.path.basename(n) for n in s.names() if n.startswith("lib/") and n.endswith(".so"))
    if "libil2cpp.so" in names:
        u["backend"] = "il2cpp"
    elif all_libs & {"libmono.so", "libmonobdwgc-2.0.so", "libmonosgen-2.0.so"}:
        u["backend"] = "mono"
    for cand in ("assets/bin/Data/globalgamemanagers", "assets/bin/Data/data.unity3d",
                 "assets/bin/Data/mainData", "assets/bin/Data/unity default resources"):
        if cand in s.index:
            m = binfmt.UNITY_VER.search(s.read(cand, 4096))
            if m:
                u["version"], u["version_source"] = m.group(1).decode(), cand
                break
    if not u["version"]:
        lib = next((l for l in libs if l.endswith("/libunity.so")), None)
        if lib:
            u["version"] = _unity_version_from_lib(s.read(lib))
            u["version_source"] = lib if u["version"] else None
    if "lib_burst_generated.so" in names:
        u["load_libs"].append("lib_burst_generated.so")
    md = "assets/bin/Data/Managed/Metadata/global-metadata.dat"
    if u["backend"] == "il2cpp":
        u["il2cpp_metadata"] = md in s.index
        if md in s.index:
            h = s.read(md, 8)
            if h[:4] == b"\xaf\x1b\xb1\xfa":
                u["metadata_version"] = int.from_bytes(h[4:8], "little")
            else:
                u["metadata_version"] = "cabecalho-incomum (possivelmente criptografado)"
    u["data_in_apk"] = any(n.startswith("assets/bin/Data/") for n in s.names())
    return u


def _gamemaker_info(s):
    g = {"data_file": None, "data_in": None, "yyc": None, "extensions": [], "chunks": {}}

    def read_chunks(f):
        ch = binfmt.gamemaker_chunks(f)
        g["chunks"] = {k: v for k, v in ch.items() if not k.startswith("_")}
        g["yyc"] = ch.get("CODE", 0) == 0
        ext = ch.get("_EXTN", b"")
        g["extensions"] = sorted(set(m.decode("latin-1") for m in
                                     re.findall(rb"[A-Za-z][A-Za-z0-9_]{3,40}(?=\x00)", ext)))[:40]

    for cand in ("assets/game.droid", "assets/game.unx", "assets/data.win"):
        if cand in s.index:
            g["data_file"], g["data_in"] = cand, "apk"
            with s.open(cand) as f:
                read_chunks(f)
            return g
    # jogos grandes trazem o game.droid dentro do OBB (portgen)
    for o in s.obbs:
        try:
            with zipfile.ZipFile(o) as z:
                if "assets/game.droid" in z.namelist():
                    g["data_file"], g["data_in"] = "assets/game.droid", os.path.basename(o)
                    with z.open("assets/game.droid") as f:
                        read_chunks(f)
                    return g
        except (OSError, zipfile.BadZipFile):
            s.notes.append("%s: OBB invalido" % os.path.basename(o))
    return g


def detect_engine(s, libs, lib_names, elfs, manifest):
    n = lib_names
    names = s.names()

    def has(*xs):
        return any(x in n for x in xs)

    if has("libunity.so"):
        return "unity", ["lib libunity.so"]
    if has("libyoyo.so"):
        return "gamemaker", ["lib libyoyo.so"]
    if has("libgodot_android.so"):
        return "godot", ["lib libgodot_android.so"]
    if has("liblove.so") or "assets/game.love" in names:
        return "love", ["liblove.so / assets/game.love"]
    if has("libUE4.so", "libUnreal.so"):
        return "unreal", ["lib libUE4.so/libUnreal.so"]
    if any(x.startswith("libcocos") for x in n):
        return "cocos2dx", ["lib libcocos*.so"]
    if has("libgdx.so"):
        return "libgdx", ["lib libgdx.so (jogo em Java/Kotlin)"]
    if has("libcorona.so"):
        return "solar2d", ["lib libcorona.so"]
    if has("libflutter.so"):
        return "flutter", ["lib libflutter.so"]
    if has("librenpython.so") or any(x.startswith("assets/x-game/") or x.startswith("assets/renpy/") for x in names):
        return "renpy", ["Ren'Py"]
    if has("libmonosgen-2.0.so", "libxamarin-app.so", "libmonodroid.so") or any(x.startswith("assemblies/") for x in names):
        return "xamarin-monogame", ["runtime Mono/Xamarin (MonoGame/FNA?)"]
    if "assets/www/js/rpg_core.js" in names or "assets/www/js/rmmz_core.js" in names:
        return "rpgmaker-mv", ["assets/www/js/rpg_core.js"]
    if "assets/www/index.html" in names or "assets/index.html" in names:
        return "html5", ["assets/www/index.html (Cordova/WebView)"]
    if has("libCore.so") and any(x.startswith("assets/META-INF/AIR") for x in names):
        return "adobe-air", ["Adobe AIR"]
    if has("liblime.so") and has("libApplicationMain.so"):
        return "haxe-lime", ["lib liblime.so + libApplicationMain.so (Haxe/Lime; confirmar hxcpp)"]
    if "assets/game.projectc" in names or "assets/game.arcd" in names:
        return "defold", ["assets/game.projectc"]
    if has("libSDL2.so", "libSDL3.so"):
        return "sdl", ["lib libSDL2.so"]
    for l, e in elfs.items():
        if set(e.get("exports_of_interest", [])) & {"android_main", "ANativeActivity_onCreate"}:
            return "native-activity", ["%s exporta android_main/ANativeActivity_onCreate" % os.path.basename(l)]
    if libs:
        return "native-jni", ["libs nativas dirigidas por Java (JNI)"]
    return "java-only", ["sem bibliotecas nativas: logica toda em dex"]


def analyze(path, deep=True):
    s = ApkSet(path)
    try:
        names = list(s.names())
        manifest = binfmt.manifest_summary(s.base.read("AndroidManifest.xml")) \
            if "AndroidManifest.xml" in s.base.namelist() else {"parsed": False}
        abis = {}
        for nme in names:
            m = re.match(r"lib/([^/]+)/([^/]+\.so)$", nme)
            if m:
                abis.setdefault(m.group(1), []).append(nme)
        arm_abi = next((a for a in ("arm64-v8a", "armeabi-v7a", "armeabi") if a in abis), None)
        libs = sorted(abis.get(arm_abi, []))
        lib_names = set(os.path.basename(l) for l in libs)

        elfs = {}
        if deep:
            for l in libs:
                if s.size(l) > 400 * 1024 * 1024:
                    continue
                elfs[l] = binfmt.parse_elf(s.read(l))

        engine, evidence = detect_engine(s, libs, lib_names, elfs, manifest)
        mid = []
        for l in sorted(lib_names):
            for rx, key, note in MIDDLEWARE:
                if re.search(rx, l):
                    mid.append({"id": key, "lib": l, "note": note})
        java = []
        for nme in names:
            if re.match(r"classes\d*\.dex$", nme) and deep:
                data = s.read(nme)
                for marker, key in DEX_MARKERS:
                    if marker in data and key not in java:
                        java.append(key)

        assets = [n for n in names if n.startswith("assets/")]
        asset_bytes = sum(s.size(n) for n in assets)
        ext_count = {}
        for nme in assets:
            e = os.path.splitext(nme)[1].lower() or "(sem ext)"
            ext_count[e] = ext_count.get(e, 0) + 1
        top_ext = dict(sorted(ext_count.items(), key=lambda kv: -kv[1])[:12])

        all_lib_names = set(os.path.basename(n) for n in names if n.startswith("lib/") and n.endswith(".so"))
        repack = [why for lib, why in REPACK_LIBS.items() if lib in all_lib_names]
        repack += ["nome de arquivo indica APK modificado (%s)" % os.path.basename(a)
                   for a in s.apks if REPACK_NAME.search(os.path.basename(a))]
        r = {
            "tool": "apkport", "schema": 2,
            "input": {"path": s.path, "apks": [os.path.basename(a) for a in s.apks],
                      "obbs": [os.path.basename(o) for o in s.obbs],
                      "sha256": _sha256(s.apks[0]) if deep else None,
                      "size_mb": round(sum(os.path.getsize(a) for a in s.apks) / 1e6, 1),
                      "notes": list(s.notes)},
            "identity": _identity(s, manifest, libs) if deep else None,
            "manifest": manifest,
            "abis": {a: len(v) for a, v in abis.items()},
            "abi_selected": arm_abi,
            "engine": {"id": engine, "evidence": evidence},
            "runtime_family": RUNTIME_FAMILY.get(engine, "none"),
            "repack": repack,
            "native_libs": [{"name": os.path.basename(l), "size_kb": s.size(l) // 1024,
                             "needed": elfs.get(l, {}).get("needed", []),
                             "undefined_count": len(elfs.get(l, {}).get("undefined", [])),
                             "jni_exports": elfs.get(l, {}).get("jni_exports", 0),
                             "entry_points": elfs.get(l, {}).get("exports_of_interest", [])}
                            for l in libs],
            "middleware": mid,
            "java_dependencies": java,
            "assets": {"files": len(assets), "size_mb": round(asset_bytes / 1e6, 1), "top_extensions": top_ext},
        }
        if engine == "unity":
            r["unity"] = _unity_info(s, libs)
        if engine == "gamemaker":
            r["gamemaker"] = _gamemaker_info(s)
        if engine == "godot":
            r["godot"] = {"major": 4 if any(n.startswith("assets/.godot/") for n in names) else
                          (3 if "assets/project.binary" in names else (2 if "assets/engine.cfb" in names else None)),
                          "pck_in_obb": bool(s.obbs) and "assets/project.binary" not in names}
        # simbolos importados que nao sao de libc/libm/GLES etc (trabalho do loader)
        if deep and engine in ("native-activity", "native-jni", "sdl", "cocos2dx", "unreal", "defold", "solar2d"):
            main = max(libs, key=s.size) if libs else None
            if main:
                und = elfs[main].get("undefined", [])
                r["main_lib"] = {"name": os.path.basename(main), "imports_total": len(und),
                                 "imports_android": sorted(x for x in und if re.match(
                                     r"(A[A-Z][A-Za-z]+_|__android_log|SL[A-Z]|sl[A-Z]|__system_property|android_)", x))[:80]}
        if engine == "love":
            r["love_game"] = "assets/game.love" in s.index
        r["flags"] = _flags(r)
        return r
    finally:
        s.close()


def _flags(r):
    f = []

    def add(level, code, msg):
        f.append({"level": level, "code": code, "message": msg})

    if not r["abi_selected"] and r["engine"]["id"] not in ("java-only", "html5", "rpgmaker-mv", "love", "renpy"):
        add("blocker", "no-arm-libs", "Sem bibliotecas ARM (lib/arm64-v8a ou armeabi-v7a). Falta o split de ABI ou o APK e x86.")
    if r["abi_selected"] in ("armeabi-v7a", "armeabi"):
        add("warn", "armhf-only", "Somente 32 bits (armeabi-v7a): exige userland armhf no firmware (ld-linux-armhf.so.3).")
    ids = {m["id"] for m in r["middleware"]}
    for why in r.get("repack", []):
        add("warn", "repack", why + ": confirme a reproducao com uma copia original")
    if "anti-piracy" in r["java_dependencies"]:
        add("warn", "anti-piracy", "Classe AntiPiracy no dex: se o jogo parar numa verificacao, registre o sinal e avalie o caminho tecnico (a regra antiga de parar o port foi revogada em 10/12/2026).")
    if "com.android.vending.CHECK_LICENSE" in r["manifest"].get("permissions", []):
        add("warn", "check-license", "O manifest pede CHECK_LICENSE: se o jogo parar em verificacao de licenca, registre o sinal e avalie o caminho tecnico (a regra antiga de parar o port foi revogada em 10/12/2026).")
    if "pairip" in ids or "pairip-licensecheck" in r["java_dependencies"] or "pairip" in r["java_dependencies"]:
        add("warn", "pairip", "Protecao pairip detectada: o lado Java/dex nao roda no port e um loader da .so pode falhar; "
                               "rotas que usam so os dados do jogo com um motor proprio nao dependem dela.")
    if "play-core/asset-delivery" in r["java_dependencies"] and not r["input"]["obbs"] and len(r["input"]["apks"]) == 1:
        add("warn", "asset-delivery", "Usa Play Asset Delivery: os dados podem estar em splits/asset packs nao fornecidos (use .xapk/.apks completo).")
    if "play-licensing(LVL)" in r["java_dependencies"]:
        add("info", "lvl", "Usa verificacao de licenca do Play (LVL): o lado Java nao roda no loader; normalmente e ignorado.")
    m = r["manifest"]
    if m.get("orientation") in ("portrait", "sensorPortrait", "userPortrait"):
        add("warn", "portrait", "Jogo em retrato: no console paisagem ficara com barras ou precisa de rotacao.")
    if "android.hardware.touchscreen" in m.get("features_required", []) or r["engine"]["id"] in ("html5", "flutter"):
        add("info", "touch", "Jogo pensado para toque: mapear ponteiro/toques no controle.")
    if not m.get("parsed"):
        add("warn", "manifest", "AndroidManifest nao pode ser lido (APK incompleto ou protobuf de .aab).")
    u = r.get("unity")
    if u:
        if u["backend"] == "il2cpp" and u["il2cpp_metadata"] is False:
            add("blocker", "no-metadata", "IL2CPP sem global-metadata.dat no APK (dados em OBB/asset pack ausente?).")
        if isinstance(u.get("metadata_version"), str):
            add("warn", "metadata-encrypted", "global-metadata.dat com cabecalho incomum; o libil2cpp do jogo deve decifrar sozinho.")
        if not u["data_in_apk"] and not r["input"]["obbs"]:
            add("blocker", "no-unity-data", "Dados Unity (assets/bin/Data) ausentes e nenhum OBB fornecido.")
        if u["backend"] == "mono" and r["abi_selected"] == "arm64-v8a":
            add("info", "mono64", "Mono em arm64 e raro; confira os players.")
        if not u["version"]:
            add("warn", "unity-version", "Versao do Unity nao encontrada nos dados nem no libunity.so.")
        if r["input"]["obbs"] and u["data_in_apk"]:
            add("info", "unity-obb", "Unity com OBB: confira se o backend escolhido le os dados do OBB.")
    if r["engine"]["id"] == "gamemaker" and not (r.get("gamemaker") or {}).get("data_file"):
        add("blocker", "no-game-droid", "GameMaker sem assets/game.droid no APK nem nos OBBs: falta o OBB do jogo?")
    g = r.get("gamemaker")
    if g:
        if g["yyc"]:
            add("warn", "gms-yyc", "GameMaker YYC (sem bytecode): pule dumps de textura/patches de bytecode; use o libyoyo.so do proprio APK.")
        if any("netflix" in e.lower() or "googleplay" in e.lower() for e in g["extensions"]):
            add("warn", "gms-extension", "Extensoes de loja (Netflix/Google Play) no chunk EXTN: causa conhecida de crash no loader.")
    if r["engine"]["id"] == "love" and not r.get("love_game"):
        add("blocker", "no-game-love", "E o runner LOVE sem assets/game.love: o jogo nao esta neste APK.")
    if r["engine"]["id"] in ("java-only", "libgdx", "flutter", "html5", "rpgmaker-mv", "adobe-air"):
        add("blocker", "no-native-route", "A logica do jogo nao esta em codigo nativo carregavel; nao ha rota de loader .so.")
    return f
