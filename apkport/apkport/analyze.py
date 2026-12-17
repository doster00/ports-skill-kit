"""Read-only inventory of an APK / XAPK / APKS / folder of splits."""
import hashlib
import os
import re
import shutil
import tempfile
import zipfile

from . import binfmt

ABIS = ("arm64-v8a", "armeabi-v7a", "armeabi", "x86_64", "x86")
MIDDLEWARE = [
    (r"libfmod(studio|ex|L)?\.so$", "fmod", "FMOD: keep the APK's ARM .so files next to the player"),
    (r"libAkSoundEngine\.so$", "wwise", "Wwise: audio may be silent or need its own backend"),
    (r"libcri_ware_unity\.so$", "criware", "CRIWARE: proprietary video/audio, usually needs a shim"),
    (r"libpairipcore\.so$", "pairip", "PairIP protection (Google Play): code is verified/encrypted; native loaders usually fail. The route stops here"),
    (r"lib_burst_generated\.so$", "burst", "Burst: native ARM plugin, loaded normally"),
    (r"libsteam_api\.so$", "steam", "Steamworks: needs a stub"),
    (r"libswappy|libgamesdk", "swappy", "Android Frame Pacing"),
    (r"libvulkan|libVkLayer", "vulkan-layers", "Bundled Vulkan layers (the target is GLES)"),
    (r"libbugsnag|libcrashlytics|libsentry", "crash-reporter", "Crash reporter: can be ignored/stubbed"),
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
# Modified-APK markers (same list as portgen): they block the route; an original, unmodified copy is required.
REPACK_LIBS = {
    "libAPKVISION.so": "modified APK (third-party repack marker)",
    "libstub.so": "possibly modified APK (repack marker)",
}
REPACK_NAME = re.compile(r"(?i)(^|[-_.])(mod|mods|modded|cracked|patched|repack)([-_.]|$)")
# Runtime families (NextOS tracks): what the game needs to run, beyond the engine name.
RUNTIME_FAMILY = {
    "unity": "unity", "gamemaker": "gamemaker", "godot": "godot", "love": "love",
    "xamarin-monogame": "mono-android", "renpy": "renpy", "haxe-lime": "haxe-lime",
    "cocos2dx": "cocos2d-x", "native-activity": "native-android", "native-jni": "native-android",
    "sdl": "native-android", "unreal": "native-android", "defold": "native-android", "solar2d": "native-android",
}


class ApkSet:
    """Unified view of one or more APKs (base + splits) and OBBs."""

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
            raise ValueError("unsupported input (use .apk, .xapk, .apks, .zip or a folder): " + path)
        if not self.apks:
            raise ValueError("no .apk found in " + path)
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
        """In a folder with APKs of different games, keep the package of the base APK (non-split)."""
        info = []
        for a in self.apks:
            try:
                with zipfile.ZipFile(a) as z:
                    m = binfmt.manifest_summary(z.read("AndroidManifest.xml"))
            except (OSError, KeyError, zipfile.BadZipFile, ValueError, IndexError) as e:
                self.notes.append("%s ignored (%s)" % (os.path.basename(a), e.__class__.__name__))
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
                self.notes.append("%s ignored (package %s, not %s)" % (os.path.basename(a), p, main))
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
    """Game identity by content (NXExtract idea): package, version and hash of the main libs and
    data. Independent of the file name and the APK signature."""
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
    """Unity version stored in libunity.so (from portgen): the highest final (f) version found."""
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
                u["metadata_version"] = "unusual-header (possibly encrypted)"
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
    # large games ship game.droid inside the OBB (portgen)
    for o in s.obbs:
        try:
            with zipfile.ZipFile(o) as z:
                if "assets/game.droid" in z.namelist():
                    g["data_file"], g["data_in"] = "assets/game.droid", os.path.basename(o)
                    with z.open("assets/game.droid") as f:
                        read_chunks(f)
                    return g
        except (OSError, zipfile.BadZipFile):
            s.notes.append("%s: invalid OBB" % os.path.basename(o))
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
        return "libgdx", ["lib libgdx.so (Java/Kotlin game)"]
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
        return "native-jni", ["native libs driven by Java (JNI)"]
    return "java-only", ["no native libraries: all logic in dex"]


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
            e = os.path.splitext(nme)[1].lower() or "(no ext)"
            ext_count[e] = ext_count.get(e, 0) + 1
        top_ext = dict(sorted(ext_count.items(), key=lambda kv: -kv[1])[:12])

        all_lib_names = set(os.path.basename(n) for n in names if n.startswith("lib/") and n.endswith(".so"))
        repack = [why for lib, why in REPACK_LIBS.items() if lib in all_lib_names]
        repack += ["file name indicates a modified APK (%s)" % os.path.basename(a)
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
        # imported symbols that are not libc/libm/GLES etc. (the loader's job)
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
        add("blocker", "no-arm-libs", "No ARM libraries (lib/arm64-v8a or armeabi-v7a). The ABI split is missing, or the APK is x86.")
    if r["abi_selected"] in ("armeabi-v7a", "armeabi"):
        add("warn", "armhf-only", "32-bit only (armeabi-v7a): requires an armhf userland in the firmware (ld-linux-armhf.so.3).")
    ids = {m["id"] for m in r["middleware"]}
    for why in r.get("repack", []):
        add("blocker", "repack", why + ": stop; only an original, unmodified copy supplied by the user is accepted")
    if "anti-piracy" in r["java_dependencies"]:
        add("warn", "anti-piracy", "AntiPiracy class in the dex: if the game stops at a check, stop the port (do not work around it).")
    if "com.android.vending.CHECK_LICENSE" in r["manifest"].get("permissions", []):
        add("warn", "check-license", "The manifest requests CHECK_LICENSE: if the game stops at a license check, stop the port (do not work around it).")
    if "pairip" in ids or "pairip-licensecheck" in r["java_dependencies"] or "pairip" in r["java_dependencies"]:
        add("blocker", "pairip", "PairIP protection detected: not supported and never worked around; "
                                  "use an unprotected build of the game from the publisher (another store).")
    if "play-core/asset-delivery" in r["java_dependencies"] and not r["input"]["obbs"] and len(r["input"]["apks"]) == 1:
        add("warn", "asset-delivery", "Uses Play Asset Delivery: the data may be in splits/asset packs that were not supplied (use the complete .xapk/.apks).")
    if "play-licensing(LVL)" in r["java_dependencies"]:
        add("info", "lvl", "Uses the Play license check (LVL): the Java side does not run in the loader. If the game stops at a license check, stop the port; do not work around it.")
    m = r["manifest"]
    if m.get("orientation") in ("portrait", "sensorPortrait", "userPortrait"):
        add("warn", "portrait", "Portrait game: on a landscape console it gets bars or needs rotation.")
    if "android.hardware.touchscreen" in m.get("features_required", []) or r["engine"]["id"] in ("html5", "flutter"):
        add("info", "touch", "Game designed for touch: map pointer/touches to the gamepad.")
    if not m.get("parsed"):
        add("warn", "manifest", "AndroidManifest could not be read (incomplete APK or .aab protobuf).")
    u = r.get("unity")
    if u:
        if u["backend"] == "il2cpp" and u["il2cpp_metadata"] is False:
            add("blocker", "no-metadata", "IL2CPP without global-metadata.dat in the APK (OBB/asset pack data missing?).")
        if isinstance(u.get("metadata_version"), str):
            add("warn", "metadata-encrypted", "global-metadata.dat has an unusual header; the game's libil2cpp should decrypt it on its own.")
        if not u["data_in_apk"] and not r["input"]["obbs"]:
            add("blocker", "no-unity-data", "Unity data (assets/bin/Data) missing and no OBB supplied.")
        if u["backend"] == "mono" and r["abi_selected"] == "arm64-v8a":
            add("info", "mono64", "Mono on arm64 is rare; check the players.")
        if not u["version"]:
            add("warn", "unity-version", "Unity version not found in the data or in libunity.so.")
        if r["input"]["obbs"] and u["data_in_apk"]:
            add("info", "unity-obb", "Unity with OBB: check that the chosen backend reads the OBB data.")
    if r["engine"]["id"] == "gamemaker" and not (r.get("gamemaker") or {}).get("data_file"):
        add("blocker", "no-game-droid", "GameMaker without assets/game.droid in the APK or the OBBs: is the game OBB missing?")
    g = r.get("gamemaker")
    if g:
        if g["yyc"]:
            add("warn", "gms-yyc", "GameMaker YYC (no bytecode): skip texture dumps/bytecode patches; use the APK's own libyoyo.so.")
        if any("netflix" in e.lower() for e in g["extensions"]):
            add("blocker", "subscription-gate", "Streaming-service (subscription/account) extension in the EXTN chunk: "
                                                "the game depends on an account gate. Stop; not supported.")
        elif any("googleplay" in e.lower() for e in g["extensions"]):
            add("warn", "gms-extension", "Store (Google Play) extension in the EXTN chunk: known cause of loader crashes. "
                                         "If the game stops at a license/entitlement check, stop the port.")
    if r["engine"]["id"] == "love" and not r.get("love_game"):
        add("blocker", "no-game-love", "This is the LOVE runner without assets/game.love: the game is not in this APK.")
    if r["engine"]["id"] in ("java-only", "libgdx", "flutter", "html5", "rpgmaker-mv", "adobe-air"):
        add("blocker", "no-native-route", "The game logic is not in loadable native code; there is no .so loader route.")
    return f
