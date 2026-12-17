"""Generate, configure, validate and pack a port in the PortMaster layout."""
import configparser
import json
import os
import re
import shutil
import subprocess
import unicodedata
import zipfile

from . import binfmt

TPL = os.path.join(os.path.dirname(__file__), "templates")
NAME_RX = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
GAME_FILE_RX = re.compile(r"(\.apk|\.xapk|\.apks|\.obb|\.ipa|libil2cpp\.so|libunity\.so|libyoyo\.so|"
                          r"global-metadata\.dat|game\.droid|game\.port|data\.win|\.pck|game\.love)$", re.I)
INI_KEYS = {
    "render": {"width": r"auto|\d{3,4}", "height": r"auto|\d{3,4}", "scale": r"0?\.\d+|1(\.0+)?",
               "aspect": r"auto|\d+:\d+", "fps": r"auto|android|desktop|\d{2,3}"},
    "quality": {"level": r"auto|low|medium|high", "texture_scale": r"1|2|4"},
    "display": {"rotate": r"auto|0|90|270", "mali": r"firmware|bundled", "system_libs": r"auto|0|1"},
    "runtime": {"name": r"[A-Za-z0-9_.-]+"},
}
ROUTE_RUNTIME = {
    "unity": ["runtime/ua_host64"],
    "gamemaker": ["runtime/gmloadernext.aarch64", "runtime/lib"],
    "godot": [], "love": [],
    "so_loader": ["runtime/{name}.aarch64"],
}


def _route_runtime(route, abis):
    """Expected runtime per route and ABI: a 32-bit-only APK uses ua_host, not ua_host64."""
    if route == "unity":
        return ["runtime/ua_host"] if "arm64-v8a" not in abis else ["runtime/ua_host64"]
    return ROUTE_RUNTIME.get(route, [])
INI_TEXT = """; apkport.ini - port settings. Edit it and open the game again. Lines starting with ; are comments.

[render]
; internal resolution. auto = the panel's. E.g.: width = 960 / height = 544
width = {render.width}
height = {render.height}
; fraction of the panel (0.25 to 1.0). 0.75 usually gives ~40% more performance with little loss
scale = {render.scale}
; auto = the panel's aspect. E.g.: 16:9 (black bars on a 4:3 panel)
aspect = {render.aspect}
; auto = the game's own. Or 30, 60 ...
fps = {render.fps}

[quality]
; auto (by RAM/SoC) | low | medium | high
level = {quality.level}
; divisor of the texture/sprite side: 1 (original), 2 (half), 4. Only on routes that support it (see README)
texture_scale = {quality.texture_scale}

[display]
; auto | 0 | 90 | 270. auto rotates when the physical panel is portrait (e.g. RG52 Mini 720x1280)
rotate = {display.rotate}
; firmware = replaces the libMali bundled in the port with the system one | bundled = uses the bundled one
mali = {display.mali}
; auto | 0 | 1. 1 = use the system glibc/SDL2/ALSA instead of the ones bundled in libs/
system_libs = {display.system_libs}

[runtime]
; PortMaster runtime (godot/love routes). E.g.: frt_3.5.2, love_11.5
name = {runtime.name}
"""
DEFAULTS = {"render.width": "auto", "render.height": "auto", "render.scale": "1.0", "render.aspect": "auto",
            "render.fps": "auto", "quality.level": "auto", "quality.texture_scale": "1",
            "display.rotate": "auto", "display.mali": "firmware", "display.system_libs": "auto",
            "runtime.name": "-"}


def slugify(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "", s.lower())
    return s or "game"


def _tpl(name, subs):
    with open(os.path.join(TPL, name), encoding="utf-8") as f:
        t = f.read()
    for k, v in subs.items():
        t = t.replace("@@%s@@" % k, str(v))
    return t


def _write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.chmod(path, mode)


def scaffold(report, plan, out, name=None, title=None, porter="apkport", runtime_dir=None, force=False):
    # A blocked plan (protection, modified APK, no route) always stops here; --force does not bypass it.
    if plan["status"] == "blocked":
        why = "; ".join(b["message"] for b in plan["blockers"]) or "engine has no route (%s)" % plan["engine"]
        raise RuntimeError("plan blocked: " + why)
    route = plan["route"]
    title = title or report["manifest"].get("label") or plan["game"]
    name = name or slugify(title)
    if not NAME_RX.match(name):
        raise ValueError("invalid portname (lowercase/digits, starting with a letter or digit): " + name)
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    script = re.sub(r"[^A-Za-z0-9 .'-]", "", ascii_title).strip() or name.capitalize()
    if not re.search(r"[A-Z]", script):
        script = script[:1].upper() + script[1:]
    root = os.path.join(out, name)
    game = os.path.join(root, name)
    if os.path.exists(root):
        if not force:
            raise FileExistsError(root + " already exists (use --force)")
    os.makedirs(game, exist_ok=True)
    m = report["manifest"]
    abis = [a for a in ("arm64-v8a", "armeabi-v7a") if a in report["abis"]]
    subs = {"PORTNAME": name, "SCRIPT": script + ".sh", "ROUTE": route, "TITLE": title.replace('"', ""),
            "PACKAGE": m.get("package") or "", "SHA256": report["input"].get("sha256") or "",
            "ABIS": " ".join(abis)}

    _write(os.path.join(root, script + ".sh"), _tpl("launcher.sh", subs), 0o755)
    _write(os.path.join(game, "tools", "apkport-env.sh"), _tpl("apkport-env.sh", subs), 0o755)
    _write(os.path.join(game, "tools", "setup-from-apk.sh"), _tpl("setup-from-apk.sh", subs), 0o755)

    d = dict(DEFAULTS)
    d.update(plan.get("defaults", {}))
    if route == "godot":
        d["runtime.name"] = {4: "godot4-CHECK", 3: "frt_3.5.2", 2: "frt_2.1.6"}.get(report.get("godot", {}).get("major"), "frt_3.5.2")
    elif route == "love":
        d["runtime.name"] = "love_11.5"
    ini = INI_TEXT
    for k, v in d.items():
        ini = ini.replace("{%s}" % k, v)
    _write(os.path.join(game, "conf", "apkport.ini"), ini)
    _write(os.path.join(game, "gamedata", "COLOQUE_SEU_APK_AQUI.txt"),
           "Copy into this folder the APK (or XAPK, or base.apk + splits + .obb) of YOUR copy of %s.\n"
           "Expected package: %s  version: %s (%s)\n" % (title, m.get("package"), m.get("version_name"), m.get("version_code")))
    _write(os.path.join(game, name + ".gptk"),
           "# gptokeyb: no mappings, only the exit hotkey (SELECT+START).\n"
           "# The controller reaches the game as an SDL gamepad. For keyboard/touch games, map here (e.g. a = enter).\n")
    os.makedirs(os.path.join(game, "runtime"), exist_ok=True)
    os.makedirs(os.path.join(game, "libs"), exist_ok=True)
    os.makedirs(os.path.join(game, "licenses"), exist_ok=True)

    if route == "unity":
        u = report.get("unity", {})
        pkg = {"package": m.get("package"), "apk": "base.apk", "version_code": m.get("version_code"),
               "version_name": m.get("version_name"), "min_sdk": m.get("min_sdk"), "target_sdk": m.get("target_sdk"),
               "meta_data": {k: (str(v).lower() if isinstance(v, bool) else str(v)) for k, v in m.get("meta_data", {}).items()},
               "abi": "@ABI@", "backend": u.get("backend"), "unity_version": u.get("version"), "source": "apk"}
        _write(os.path.join(game, "tools", "android_package.json.in"), json.dumps(pkg, indent=1) + "\n")
    elif route == "gamemaker":
        gm = {"save_dir": "saves", "apk_path": "game.port", "show_cursor": False, "disable_controller": False,
              "disable_depth": False, "disable_extensions": True, "disable_joystick": False,
              "disable_rumble": False, "rumble_scale": 4.0, "disable_texhack": False}
        _write(os.path.join(game, "gmloader.json"), json.dumps(gm, indent=4) + "\n")
    elif route == "so_loader":
        os.makedirs(os.path.join(root, "runtime-src"), exist_ok=True)
        shutil.copy(os.path.join(TPL, "apkport_cfg.h"), os.path.join(root, "runtime-src", "apkport_cfg.h"))

    copied = []
    if runtime_dir and os.path.isdir(runtime_dir):
        for f in sorted(os.listdir(runtime_dir)):
            src = os.path.join(runtime_dir, f)
            dst = os.path.join(game, "runtime", f)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
            copied.append(f)
    missing = [p.format(name=name) for p in _route_runtime(route, abis)
               if not os.path.exists(os.path.join(game, p.format(name=name)))]

    arch = ["aarch64"] if "arm64-v8a" in abis or route in ("godot", "love") else ["armhf"]
    rt = None
    if route in ("godot", "love"):
        rt = d["runtime.name"] + ".squashfs"
    port_json = {
        "version": 2, "name": name + ".zip", "items": [script + ".sh", name], "items_opt": None,
        "attr": {"title": title, "porter": [porter],
                 "desc": "%s (Android build) running natively on Linux ARM. Route: %s." % (title, route),
                 "inst": "Requires your own copy of the Android game. Copy the APK/XAPK to ports/%s/gamedata and open the port; the first launch installs it." % name,
                 "genres": ["other"], "image": {}, "rtr": False, "exp": True, "runtime": rt,
                 "reqs": [] if "aarch64" in arch else ["armhf"], "arch": arch}}
    _write(os.path.join(root, "port.json"), json.dumps(port_json, indent=4, ensure_ascii=False) + "\n")
    _write(os.path.join(root, "gameinfo.xml"),
           '<?xml version="1.0" encoding="utf-8"?>\n<gameList>\n  <game>\n    <path>./%s.sh</path>\n    <name>%s</name>\n'
           '    <desc>%s</desc>\n    <developer></developer>\n    <publisher></publisher>\n    <genre>Other</genre>\n'
           '    <image>./%s/screenshot.png</image>\n  </game>\n</gameList>\n'
           % (script, _xml(title), _xml(port_json["attr"]["desc"]), name))
    _write(os.path.join(root, "README.md"), _readme(title, name, plan, missing))
    todo = _todo(report, plan, name, missing)
    _write(os.path.join(root, "PORT_PLAN.json"),
           json.dumps({"plan": plan, "analysis": report, "todo": todo,
                       "runtime_files": _route_runtime(route, abis)}, indent=1, ensure_ascii=False) + "\n")
    return {"port_dir": root, "portname": name, "script": script + ".sh", "route": route,
            "runtime_copied": copied, "runtime_missing": missing, "todo": todo}


def _xml(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _todo(report, plan, name, missing):
    t = []
    for p in missing:
        t.append({"id": "runtime", "do": "Put %s in %s/ (source: %s)" % (p, name, plan.get("backend_source"))})
    t.append({"id": "screenshot", "do": "Add a 4:3 screenshot.png (or .jpg) at the port root, taken on the device"})
    t.append({"id": "metadata", "do": "Review port.json (genres, desc, porter) and gameinfo.xml"})
    t.append({"id": "licenses", "do": "Put the license of each distributed runtime binary in %s/licenses/" % name})
    if plan["route"] == "so_loader":
        t.append({"id": "loader", "do": "Build the game loader as runtime/%s.aarch64 reading runtime-src/apkport_cfg.h" % name})
    if plan["route"] == "godot":
        t.append({"id": "godot-version", "do": "Check the exact Godot version of the game and set [runtime] name in apkport.ini and 'runtime' in port.json"})
    for w in plan["warnings"]:
        t.append({"id": "warn:" + w["code"], "do": w["message"]})
    t.append({"id": "device-test", "do": "Test on the device; on failure run `apkport doctor <log.txt>`"})
    return t


def _readme(title, name, plan, missing):
    knobs = "\n".join("| `%s` | %s |" % kv for kv in plan.get("knobs", {}).items())
    return """## Notes

%s for Linux ARM handheld consoles (RK3326 / RK3562 / RK3566), from the Android build.
This port does NOT contain game files: you need your own copy.

Route: `%s` (%s)

## Installation

1. Copy the contents of the zip into the `ports/` folder of the card.
2. Copy your APK (or XAPK; or `base.apk` + splits + `.obb`) to `ports/%s/gamedata/`.
3. Open the game from the Ports menu. The first launch installs it (log in `ports/%s/patchlog.txt`).

## Settings (resolution and quality)

Edit `ports/%s/conf/apkport.ini`:

| setting | effect on this route |
|---|---|
%s

- `display.mali = firmware`: if the port bundles a `libMali.so` in `libs/`, it is replaced by the firmware's Mali.
- `display.rotate = auto`: on a portrait physical panel it uses the system glibc/SDL2/ALSA so the image comes out landscape.

Diagnostics: `ports/%s/log.txt` (the first `[apkport]` line shows the SoC, panel, render and Mali used).

## Thanks

Generated with apkport. Runtime: %s.
""" % (title, plan["route"], plan.get("backend") or "-", name, name, name, knobs or "| - | - |", name,
       plan.get("backend_source") or "-")


# ------------------------------------------------------------------ config --
def _find_game_dir(port_dir):
    port_dir = os.path.abspath(port_dir)
    n = os.path.basename(port_dir.rstrip("/"))
    for cand in (os.path.join(port_dir, n), port_dir):
        if os.path.isfile(os.path.join(cand, "conf", "apkport.ini")):
            return cand
    raise FileNotFoundError("conf/apkport.ini not found in " + port_dir)


def config_get(port_dir):
    ini = os.path.join(_find_game_dir(port_dir), "conf", "apkport.ini")
    cp = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    cp.read(ini, encoding="utf-8")
    return {"%s.%s" % (s, k): v for s in cp.sections() for k, v in cp[s].items()}


def config_set(port_dir, pairs):
    """Change keys while preserving the file's comments."""
    ini = os.path.join(_find_game_dir(port_dir), "conf", "apkport.ini")
    with open(ini, encoding="utf-8") as f:
        lines = f.read().split("\n")
    for key, val in pairs.items():
        sec, _, k = key.partition(".")
        rx = INI_KEYS.get(sec, {}).get(k)
        if not rx:
            raise KeyError("unknown key: %s (valid: %s)" % (
                key, ", ".join("%s.%s" % (s, x) for s in INI_KEYS for x in INI_KEYS[s])))
        if not re.fullmatch(rx, val):
            raise ValueError("invalid value for %s: %r (accepts: %s)" % (key, val, rx))
        cur, done = None, False
        for i, ln in enumerate(lines):
            st = ln.strip()
            if st.startswith("["):
                cur = st.strip("[]")
            elif cur == sec and re.match(r"\s*%s\s*=" % re.escape(k), ln):
                lines[i] = "%s = %s" % (k, val)
                done = True
                break
        if not done:
            raise KeyError("%s is not in apkport.ini" % key)
    with open(ini, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return config_get(port_dir)


# ---------------------------------------------------------------- validate --
def validate(port_dir, max_glibc="2.30"):
    root = os.path.abspath(port_dir)
    name = os.path.basename(root.rstrip("/"))
    issues = []

    def add(level, code, msg):
        issues.append({"level": level, "code": code, "message": msg})

    if not NAME_RX.match(name):
        add("error", "portname", "invalid port folder name: " + name)
    for f in ("port.json", "README.md", "gameinfo.xml"):
        if not os.path.isfile(os.path.join(root, f)):
            add("error", "missing", "missing " + f)
    if not any(os.path.isfile(os.path.join(root, "screenshot." + e)) for e in ("png", "jpg")):
        add("warn", "screenshot", "missing screenshot.png/jpg (required to submit to PortMaster)")
    scripts = [f for f in os.listdir(root) if f.endswith(".sh")] if os.path.isdir(root) else []
    if len(scripts) != 1:
        add("error", "script", "there must be exactly one .sh script at the root (found %d)" % len(scripts))
    elif not re.search(r"[A-Z]", scripts[0]):
        add("warn", "script-name", "the script name must have uppercase letters (e.g. 'Port Name.sh')")
    if not os.path.isdir(os.path.join(root, name)):
        add("error", "portdir", "missing folder %s/%s" % (name, name))
    pj = None
    try:
        with open(os.path.join(root, "port.json"), encoding="utf-8") as f:
            pj = json.load(f)
    except Exception as e:  # noqa: BLE001
        if os.path.isfile(os.path.join(root, "port.json")):
            add("error", "port.json", "invalid JSON: %s" % e)
    if pj:
        if pj.get("version") != 2:
            add("error", "port.json", "version must be 2")
        if pj.get("name") != name + ".zip":
            add("error", "port.json", "name must be %s.zip" % name)
        items = pj.get("items") or []
        if scripts and scripts[0] not in items or name not in [i.rstrip("/") for i in items]:
            add("error", "port.json", "items must list the script and the port folder")
        a = pj.get("attr", {})
        for k in ("title", "porter", "desc", "inst", "genres", "arch"):
            if not a.get(k):
                add("error", "port.json", "attr.%s is empty" % k)
        if not isinstance(a.get("rtr"), bool):
            add("error", "port.json", "attr.rtr must be a boolean")

    elf_files = []
    for d, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            if rel.startswith(os.path.join(name, "gamedata")):
                if GAME_FILE_RX.search(f):
                    add("error", "game-files", "game file inside the port (do not distribute): " + rel)
                continue
            if GAME_FILE_RX.search(f):
                add("error", "game-files", "game file inside the port (do not distribute): " + rel)
            if f.endswith(".sh"):
                r = subprocess.run(["bash", "-n", p], capture_output=True, text=True)
                if r.returncode:
                    add("error", "shell", "%s: %s" % (rel, r.stderr.strip()[:300]))
                with open(p, "rb") as fh:
                    if b"\r\n" in fh.read():
                        add("error", "crlf", rel + " has CRLF line endings (breaks on the device)")
            else:
                with open(p, "rb") as fh:
                    head = fh.read(4)
                if head == b"\x7fELF" and os.path.getsize(p) < 300 * 1024 * 1024:
                    elf_files.append((rel, p))
    for rel, p in elf_files:
        with open(p, "rb") as fh:
            buf = fh.read()
        e = binfmt.parse_elf(buf, want_symbols=False)
        if e.get("machine") not in ("aarch64", "arm"):
            add("error", "elf-arch", "%s is %s (must be aarch64/arm)" % (rel, e.get("machine")))
        g = binfmt.max_glibc(buf)
        if g and tuple(map(int, g.split("."))) > tuple(map(int, max_glibc.split("."))):
            add("warn", "glibc", "%s requires GLIBC_%s (> %s): will not open on older firmwares (ArkOS = 2.30)" % (rel, g, max_glibc))
        if re.match(r"libmali|libMali", os.path.basename(rel)):
            add("warn", "bundled-mali", rel + ": bundled Mali; keep display.mali=firmware so the device uses its own")
    plan_file = os.path.join(root, "PORT_PLAN.json")
    if os.path.isfile(plan_file):
        with open(plan_file, encoding="utf-8") as f:
            pl = json.load(f)
        route = pl["plan"]["route"]
        # "runtime_files" in PORT_PLAN.json replaces the route default (e.g. a 32-bit loader
        # with another name, like fifa14-host + libfifa14.so)
        for p in pl.get("runtime_files") or ROUTE_RUNTIME.get(route, []):
            p = p.format(name=name)
            if not os.path.exists(os.path.join(root, name, p)):
                add("error", "runtime", "missing %s/%s (route %s)" % (name, p, route))
    ok = not any(i["level"] == "error" for i in issues)
    return {"port_dir": root, "ok": ok, "errors": sum(i["level"] == "error" for i in issues),
            "warnings": sum(i["level"] == "warn" for i in issues), "issues": issues}


def pack(port_dir, out_zip=None, force=False):
    root = os.path.abspath(port_dir)
    name = os.path.basename(root.rstrip("/"))
    v = validate(root)
    if any(i["code"] == "game-files" for i in v["issues"]):
        raise RuntimeError("game files found inside the port: remove them (--force does not bypass this)")
    if not v["ok"] and not force:
        raise RuntimeError("validation failed (%d errors); fix it or use --force" % v["errors"])
    out_zip = out_zip or os.path.join(os.path.dirname(root), name + ".zip")
    skip_top = {"PORT_PLAN.json", "runtime-src"}
    n = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for d, dirs, files in os.walk(root):
            rel_d = os.path.relpath(d, root)
            if rel_d == ".":
                dirs[:] = [x for x in dirs if x not in skip_top]
            for f in sorted(files):
                rel = os.path.normpath(os.path.join(rel_d, f))
                if rel in skip_top or f in ("log.txt", "log.prev.txt", "patchlog.txt", ".installed"):
                    continue
                if rel.startswith(os.path.join(name, "gamedata")) and GAME_FILE_RX.search(f):
                    continue
                # installed layout: script + <name>/ at the root; metadata (port.json, README...) inside <name>/
                arc = rel if (rel_d != "." or f.endswith(".sh")) else os.path.join(name, f)
                zi = zipfile.ZipInfo.from_file(os.path.join(d, f), arc)
                zi.compress_type = zipfile.ZIP_DEFLATED
                if f.endswith(".sh") or "runtime" in rel.split(os.sep):
                    zi.external_attr = (0o755 | 0o100000) << 16
                with open(os.path.join(d, f), "rb") as fh:
                    z.writestr(zi, fh.read())
                n += 1
    return {"zip": out_zip, "files": n, "size_kb": os.path.getsize(out_zip) // 1024, "validation": v}
