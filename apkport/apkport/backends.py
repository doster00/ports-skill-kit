"""Backends: what actually generates the port for each route.

apkport does not reimplement generators that already work. It chooses, in order of attempt, among:

  portgen-unity      portgen (dArkOS templates): unity6-gles3 (Unity 2022+ IL2CPP) or dtr-loader (up to 2021)
  portgen-gamemaker  portgen: gmloader-next
  pmunity-apk        portmaster-unity, route D (the game's own Android player via ua_host/ua_host64)
  apkport            apkport's own scaffold (Godot, LOVE, .so loader; and Unity/GameMaker without the tools above)

Where the tools live: --tool NAME=DIR, the APKPORT_<NAME> variable (PORTGEN, PMUNITY) or
~/.config/apkport/tools.json ({"portgen": "...", "pmunity": "..."}).
"""
import json
import os
import re
import subprocess
import sys

TOOL_FILES = {"portgen": "portgen.py", "pmunity": os.path.join("convert", "pmunity")}

# Settings each backend accepts. Catalog fixes (fixes.json) only use these keys.
KNOBS = {
    "portgen-unity": {
        "fps": "30 or 60 (default 30)",
        "zram": "MB of zram during the session (game larger than RAM)",
        "swap_ab": "swap A and B",
        "bool_safe": "bool.Parse does not throw (diagnostic for a save that hangs)",
        "input_ids": "new Input System that ignores the gamepad",
        "noop": "void methods to neutralize, Class::Method:nparams[,...]",
        "load_libs": "extra libraries to load",
        "flag_files": "option files in the game folder: fps60, cutscenes, pro, lowmem, cursor, shots",
    },
    "portgen-gamemaker": {
        "fps": "30 or 60",
        "zram": "MB of zram during the session",
    },
    "pmunity-apk": {
        "abi": "arm64-v8a or armeabi-v7a (chosen player)",
        "il2cpp": "32-bit Mono compiled to IL2CPP arm64 (player.il2cpp)",
    },
    "apkport": {
        "ini": "conf/apkport.ini keys (render.*, quality.*, display.*)",
    },
}


def load_tools(explicit=None):
    """Folders of the external tools, without guessing personal paths."""
    tools = {}
    cfg = os.path.join(os.path.expanduser("~"), ".config", "apkport", "tools.json")
    if os.path.isfile(cfg):
        with open(cfg, encoding="utf-8") as f:
            tools.update(json.load(f))
    for name in TOOL_FILES:
        env = os.environ.get("APKPORT_" + name.upper())
        if env:
            tools[name] = env
    tools.update(explicit or {})
    found = {}
    for name, path in tools.items():
        if name in TOOL_FILES and path:
            path = os.path.abspath(os.path.expanduser(path))
            found[name] = {"path": path, "ok": os.path.exists(os.path.join(path, TOOL_FILES[name]))}
    return found


def _unity_major(v):
    m = re.match(r"(\d+)\.", v or "")
    return int(m.group(1)) if m else None


def candidates(report, tools):
    """Ordered list of attempts for this APK. Each item: backend, variant, reason and whether the
    tool is available. The first available one is chosen by `generate --backend auto`."""
    eng = report["engine"]["id"]
    abi = report.get("abi_selected")
    blockers = [f for f in report["flags"] if f["level"] == "blocker"]
    out = []

    def add(backend, variant, why, needs=None):
        ok = True if needs is None else bool(tools.get(needs, {}).get("ok"))
        out.append({"backend": backend, "variant": variant, "why": why, "tool": needs, "available": ok})

    if blockers:
        return out
    if eng == "unity":
        u = report.get("unity", {})
        major = _unity_major(u.get("version"))
        if u.get("backend") == "il2cpp" and abi == "arm64-v8a":
            if major and major >= 2022:
                add("portgen-unity", "unity6-gles3", "Unity %s IL2CPP: template tested on dArkOS (RG52)" % u.get("version"), "portgen")
                add("pmunity-apk", "arm64-v8a", "the game's Android player via ua_host64", "pmunity")
            else:
                add("pmunity-apk", "arm64-v8a", "Unity %s IL2CPP: the game's player via ua_host64" % u.get("version"), "pmunity")
                add("portgen-unity", "dtr-loader", "dtr-loader (experimental: package of another recorded game)", "portgen")
        elif u.get("backend") == "mono":
            add("pmunity-apk", "armeabi-v7a", "Unity Mono: the game's armv7 player (needs an armhf userland)", "pmunity")
            add("pmunity-apk", "il2cpp-arm64", "Unity Mono compiled to IL2CPP arm64 (64-bit-only systems)", "pmunity")
        add("apkport", "unity-ua_host", "apkport scaffold with ua_host from portmaster-unity (binary supplied by hand)")
    elif eng == "gamemaker":
        g = report.get("gamemaker", {})
        if g.get("yyc"):
            add("apkport", "gamemaker-yyc", "YYC: manual scaffold only (no bytecode patching)")
        else:
            add("portgen-gamemaker", "gmloadernext", "GameMaker VM: gmloader-next", "portgen")
            add("apkport", "gamemaker", "apkport scaffold with gmloader-next supplied by hand")
    elif eng in ("godot", "love"):
        add("apkport", eng, "PortMaster runtime")
    elif eng in ("native-activity", "native-jni", "sdl", "cocos2dx", "unreal", "defold", "solar2d", "haxe-lime"):
        add("apkport", "so_loader", "own .so loader: C code has to be written (needs-work)")
    return out


def pick(report, tools, wanted="auto"):
    cands = candidates(report, tools)
    if wanted != "auto":
        bk, _, var = wanted.partition(":")
        for c in cands:
            if c["backend"] == bk and (not var or c["variant"] == var):
                return c, cands
        raise ValueError("backend %s does not apply to this APK (options: %s)" % (
            wanted, ", ".join("%s:%s" % (c["backend"], c["variant"]) for c in cands) or "none"))
    for c in cands:
        if c["available"]:
            return c, cands
    raise ValueError("no backend available for this APK (%s). Attempts: %s" % (
        report["engine"]["id"], "; ".join("%s:%s (%s)" % (c["backend"], c["variant"],
                                                          "ok" if c["available"] else "tool %s missing" % c["tool"])
                                         for c in cands) or "no route"))


def _slug(s):
    return re.sub(r"[^a-z0-9]", "", s.lower()) or "game"


def generate_portgen(cand, report, src, out, title, slug, knobs, tools, targets="rg52", dev=None):
    """Call `portgen new --yes` and return where the port ended up."""
    pg = os.path.join(tools["portgen"]["path"], "portgen.py")
    cmd = [sys.executable, pg, "new", src, "--yes", "--name", title, "--slug", _slug(slug),
           "--dev", dev or "the game's rights holders", "--targets", targets,
           "--fps", str(knobs.get("fps", 30)), "--out", out]
    if knobs.get("zram"):
        cmd += ["--zram", str(knobs["zram"])]
    for k in ("swap_ab", "bool_safe", "input_ids"):
        if knobs.get(k):
            cmd.append("--" + k.replace("_", "-"))
    if cand["backend"] == "portgen-unity":
        cmd += ["--noop", knobs.get("noop") or "-", "--load-libs",
                knobs.get("load_libs") or " ".join(report.get("unity", {}).get("load_libs", [])) or "-"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"(?:Generated in|Gerado em): (.+)", p.stdout)
    if p.returncode not in (0, 1) or not m:
        raise RuntimeError("portgen failed (code %d): %s" % (p.returncode, (p.stderr or p.stdout)[-800:]))
    port = m.group(1).strip()
    game = os.path.join(port, _slug(slug))
    for flag in knobs.get("flag_files", []):
        if flag in ("fps60", "cutscenes", "pro", "lowmem", "cursor", "shots"):
            open(os.path.join(game, flag), "w").close()
    problems = re.findall(r"(?:PROBLEM|PROBLEMA): (.+)", p.stdout)
    return {"backend": cand["backend"], "variant": cand["variant"], "port_dir": port, "game_dir": game,
            "launcher": os.path.join(port, title + ".sh"), "problems": problems, "knobs": knobs,
            # run-console.sh stops the frontend, runs the game and gives the frontend back (same path as the menu)
            "run_cmd": "bash ./run-console.sh 0", "data_dir": None, "log_file": "launch.log",
            "stdout": p.stdout[-2000:]}
