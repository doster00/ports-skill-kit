"""Route (backend) selection and step plan for an analyzed APK plus a console profile."""
import json
import os

DATA = os.path.join(os.path.dirname(__file__), "data")


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def devices():
    return load("devices.json")


def routes():
    return load("routes.json")


def resolve_device(key):
    d = devices()
    key = (key or "generic").lower()
    for k, v in d["profiles"].items():
        if key == k or key in v.get("aliases", []):
            return k, v
    raise KeyError("unknown console profile: %s (available: %s)" % (key, ", ".join(d["profiles"])))


def make_plan(report, device_key="generic", backend_dirs=None):
    backend_dirs = backend_dirs or {}
    dk, dev = resolve_device(device_key)
    rts = routes()
    eng = report["engine"]["id"]
    route_id = rts["engine_to_route"].get(eng, "unsupported")
    route = dict(rts["routes"][route_id])
    blockers = [f for f in report["flags"] if f["level"] == "blocker"]
    warnings = [f for f in report["flags"] if f["level"] == "warn"]
    notes = []
    abi = report.get("abi_selected")
    apk = report["input"]["path"]

    if abi in ("armeabi-v7a", "armeabi") and not dev.get("armhf_userland", "probe") is True:
        notes.append("APK is 32-bit only: confirm on the device with tools/probe-console.sh (ARMHF field). "
                     "It will not run without an armhf userland, except Unity Mono via `pmunity apk --il2cpp`.")
    if route_id == "unity":
        u = report.get("unity", {})
        if u.get("backend") == "mono" and abi != "arm64-v8a":
            route["alt"] = "32-bit Mono on 64-bit-only firmware: `pmunity apk <apk> out/ --target arm64 --il2cpp`"
    if route_id == "gamemaker":
        g = report.get("gamemaker", {})
        if g.get("yyc"):
            notes.append("YYC: do not run UndertaleModTool steps that depend on bytecode (texture dump / code patch).")
        if g.get("extensions"):
            notes.append("Extensions in EXTN: keep \"disable_extensions\": true in gmloader.json (already the generated default).")
    mem = dev.get("ram_mb_typical")
    if mem and report["assets"]["size_mb"] > mem * 1.5:
        notes.append("Data (%s MB) is much larger than typical RAM (%s MB): start with quality.level=low and render.scale=0.75."
                     % (report["assets"]["size_mb"], mem))

    q = "'" + apk.replace("'", "'\\''") + "'"
    name = (report["manifest"].get("label") or report["manifest"].get("package") or "game")
    steps = []
    for st in route.get("steps", []):
        st = dict(st)
        st["cmd"] = [c.replace("{apk}", q).replace("{backend}", backend_dirs.get(route.get("backend"), "<%s>" % route.get("backend")))
                     for c in st.get("cmd", [])]
        steps.append(st)

    status = "blocked" if blockers or route_id == "unsupported" else ("needs-work" if route.get("effort") == "high" else "ready")
    return {
        "tool": "apkport", "schema": 1, "game": name, "package": report["manifest"].get("package"),
        "engine": eng, "route": route_id, "status": status, "backend": route.get("backend"),
        "backend_source": route.get("source"), "effort": route.get("effort"),
        "abi": abi, "device": dk, "device_profile": dev,
        "knobs": route.get("knobs", {}), "steps": steps,
        "alternatives": rts.get("alternatives_by_engine", {}).get(eng, []) + route.get("alternatives", []), "alt": route.get("alt"),
        "blockers": blockers, "warnings": warnings, "notes": notes,
        "defaults": suggest_defaults(report, dev),
    }


def suggest_defaults(report, dev):
    """Initial conf/apkport.ini values for the SoC."""
    tier = dev.get("tier", "mid")
    low = tier == "low"
    heavy = report["assets"]["size_mb"] > 1500 or report.get("unity", {}).get("backend") == "il2cpp" and report["assets"]["size_mb"] > 800
    return {
        "render.scale": "0.75" if (low or heavy) else "1.0",
        "render.fps": "30" if low and heavy else "auto",
        "quality.level": "low" if low else ("medium" if heavy else "high"),
        "quality.texture_scale": "2" if low and heavy else "1",
        "display.mali": "firmware",
        "display.rotate": "auto",
    }
