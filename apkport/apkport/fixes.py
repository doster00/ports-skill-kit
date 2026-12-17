"""Fix catalog (data/fixes.json): what to apply before the 1st attempt and after each one."""
import json
import os
import re

DATA = os.path.join(os.path.dirname(__file__), "data", "fixes.json")


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def merge(knobs, extra):
    """Merge settings: flag_files are unioned, ini is merged, everything else is replaced."""
    out = dict(knobs)
    for k, v in extra.items():
        if k == "flag_files":
            out[k] = sorted(set(out.get(k, [])) | set(v))
        elif k == "ini":
            out[k] = dict(out.get(k, {}), **v)
        else:
            out[k] = v
    return out


def _cond(name, report, probe):
    m = report.get("manifest", {})
    if name == "touch_required":
        return "android.hardware.touchscreen" in m.get("features_required", [])
    if name == "data_over_ram":
        try:
            ram = int((probe or {}).get("ram_mb") or 0)
        except ValueError:
            ram = 0
        return bool(ram) and report["assets"]["size_mb"] > ram * 1.2
    if name == "unity_burst":
        return "lib_burst_generated.so" in (report.get("unity") or {}).get("load_libs", [])
    return False


def proactive(report, backend, probe=None):
    """Settings and suggestions for the 1st attempt, from the inventory and the console."""
    cat, knobs, applied, suggest = load(), {}, [], []
    for r in cat["proactive"]:
        if backend in r["backends"] and _cond(r["if"], report, probe):
            if r.get("auto"):
                knobs = merge(knobs, r["set"])
                applied.append(r["id"])
            else:
                suggest.append({"id": r["id"], "suggest": r["suggest"], "why": r["why"]})
    return knobs, applied, suggest


def diagnose(log_text, result, backend, already=()):
    """After an attempt: automatic rules not yet applied, and suggestions."""
    cat, auto, suggest = load(), [], []
    for r in cat["rules"]:
        if backend not in r["backends"] or r["id"] in already:
            continue
        w = r["when"]
        hit, evidence = False, None
        if w.get("log"):
            m = re.search(w["log"], log_text or "", re.I)
            if m:
                hit, evidence = True, log_text[max(0, m.start() - 80):m.end() + 80].strip()
        if not hit and w.get("or_min_mem_avail_mb") and result:
            mm = result.get("min_mem_avail_mb") or 0
            if 0 < mm <= w["or_min_mem_avail_mb"]:
                hit, evidence = True, "free memory dropped to %s MB" % mm
        if not hit and w.get("level") and result and result.get("level") == w["level"]:
            hit, evidence = True, "level %s" % w["level"]
        if hit:
            item = {"id": r["id"], "why": r["why"], "source": r["source"], "evidence": evidence}
            if r.get("auto"):
                auto.append(dict(item, set=r["set"]))
            else:
                suggest.append(dict(item, suggest=r["suggest"]))
    return auto, suggest
