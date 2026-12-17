"""CLI. Every command accepts --json: stdout becomes a single JSON object; errors come out as {"error": ...} with exit code != 0."""
import argparse
import json
import sys

import os
import time

from . import __version__, analyze as an, backends as bk, doctor as doc, plan as pl, port as pt


def _out(args, obj, text):
    if args.json:
        json.dump(obj, sys.stdout, indent=1, ensure_ascii=False)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(text(obj).rstrip() + "\n")


def _t_analyze(r):
    m = r["manifest"]
    L = ["%s  (%s)  v%s" % (m.get("label") or "?", m.get("package") or "?", m.get("version_name")),
         "engine: %s  [%s]" % (r["engine"]["id"], "; ".join(r["engine"]["evidence"])),
         "ABIs: %s  -> %s" % (", ".join(r["abis"]) or "none", r["abi_selected"]),
         "assets: %s files, %s MB | orientation: %s | GLES: %s | SDK %s-%s" % (
             r["assets"]["files"], r["assets"]["size_mb"], m.get("orientation"), m.get("gles_version"),
             m.get("min_sdk"), m.get("target_sdk"))]
    for k in ("unity", "gamemaker", "godot"):
        if k in r:
            L.append("%s: %s" % (k, json.dumps({a: b for a, b in r[k].items() if a != "chunks"}, ensure_ascii=False)))
    if r["native_libs"]:
        L.append("libs: " + ", ".join("%s(%dk)" % (l["name"], l["size_kb"]) for l in r["native_libs"][:14]))
    if r["middleware"]:
        L.append("middleware: " + ", ".join(x["id"] for x in r["middleware"]))
    if r["java_dependencies"]:
        L.append("java: " + ", ".join(r["java_dependencies"]))
    L += ["[%s] %s: %s" % (f["level"], f["code"], f["message"]) for f in r["flags"]]
    return "\n".join(L)


def _t_plan(p):
    L = ["%s -> route %s (%s) | status: %s | effort: %s | console: %s" % (
        p["game"], p["route"], p["backend"], p["status"], p["effort"], p["device"])]
    L += ["  BLOCKER %s: %s" % (b["code"], b["message"]) for b in p["blockers"]]
    L += ["  warning %s: %s" % (b["code"], b["message"]) for b in p["warnings"]]
    L += ["  note: " + n for n in p["notes"]]
    for i, s in enumerate(p["steps"], 1):
        L.append("  %d. [%s] %s" % (i, s["where"], s["desc"]))
        L += ["       $ " + c for c in s["cmd"]]
    if p["knobs"]:
        L.append("  settings:")
        L += ["    %-24s %s" % kv for kv in p["knobs"].items()]
    L += ["  alternative: " + a for a in p["alternatives"]]
    L.append("  suggested defaults: " + ", ".join("%s=%s" % kv for kv in p["defaults"].items()))
    return "\n".join(L)


def _q(s):
    return "'" + s.replace("'", "'\\''") + "'"


def _knob_value(k, v):
    if k == "flag_files":
        return [x for x in v.split("+") if x]
    if v.isdigit():
        return int(v)
    return v


def _titles(a, r):
    title = a.title or r["manifest"].get("label") or a.name or r["manifest"].get("package") or "Game"
    return title, a.name or pt.slugify(title)


def _gen_one(r, cand, apk, out, title, slug, knobs, tools, targets="rg52", dev=None, device="generic", runtime_dir=None):
    os.makedirs(out, exist_ok=True)
    if cand["backend"] in ("portgen-unity", "portgen-gamemaker"):
        return bk.generate_portgen(cand, r, apk, out, title, slug, knobs, tools, targets, dev)
    if cand["backend"] == "apkport":
        p_ = pl.make_plan(r, device)
        s = pt.scaffold(r, p_, out, slug, title, "apkport", runtime_dir, False)
        if knobs.get("ini"):
            pt.config_set(s["port_dir"], knobs["ini"])
        return {"backend": "apkport", "variant": cand["variant"], "port_dir": s["port_dir"], "problems": [],
                "todo": s["todo"], "runtime_missing": s["runtime_missing"], "knobs": knobs,
                "game_dir": os.path.join(s["port_dir"], slug), "run_cmd": "bash ../%s" % _q(title + ".sh"),
                "data_dir": "gamedata", "log_file": "log.txt"}
    raise NotImplementedError("backend %s is not implemented in generate yet (phase 4 of PLANO-V2)" % cand["backend"])


def _apk_files(apk, r):
    base = os.path.dirname(os.path.abspath(apk)) if os.path.isfile(apk) else apk
    return [os.path.join(base, n) for n in r["input"]["apks"] + r["input"]["obbs"]]


def _generate(a):
    r = an.analyze(a.apk)
    tools = bk.load_tools(dict(x.split("=", 1) for x in a.tool))
    cand, cands = bk.pick(r, tools, a.backend)
    knobs = {k: _knob_value(k, v) for k, v in (x.split("=", 1) for x in a.set)}
    title, slug = _titles(a, r)
    res = _gen_one(r, cand, a.apk, a.out, title, slug, knobs, tools, a.targets, a.dev, a.device, a.runtime_dir)
    apks = _apk_files(a.apk, r)
    run = {"tool": "apkport", "schema": 1, "apk": os.path.abspath(a.apk), "apks": apks, "identity": r.get("identity"),
           "engine": r["engine"]["id"], "unity": r.get("unity"), "candidates": cands,
           "attempts": [dict({k: res.get(k) for k in ("backend", "variant", "port_dir", "game_dir", "run_cmd",
                                                     "data_dir", "log_file")},
                             n=1, knobs=knobs, level="gerado", tested_on_device=False)]}
    res["run_file"] = os.path.join(os.path.dirname(res["port_dir"].rstrip("/\\")), "apkport-run.json")
    _save_run(res["run_file"], run)
    res["candidates"] = cands
    return res


def _save_run(path, run):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=1, ensure_ascii=False)


def _load_run(path):
    if os.path.isdir(path):
        for cand in (os.path.join(path, "apkport-run.json"), os.path.join(os.path.dirname(path.rstrip("/\\")), "apkport-run.json")):
            if os.path.isfile(cand):
                path = cand
                break
    with open(path, encoding="utf-8") as f:
        return path, json.load(f)


def _device(a):
    from . import remote
    return remote.Device(a.device_ssh, password=a.password or os.environ.get("APKPORT_SSH_PASS"))


def _try(a):
    """Install the last attempt on the console, open it, collect evidence and record the level."""
    from . import remote
    path, run = _load_run(a.run)
    att = run["attempts"][-1]
    dev = _device(a)
    gen = {k: att.get(k) for k in ("port_dir", "game_dir", "backend", "variant")}
    d = remote.deploy(dev, gen, run["apks"], data_dir=att.get("data_dir"), force=a.force)
    ev_dir = os.path.join(os.path.dirname(path), "evidencias", "tentativa-%d" % att["n"])
    res = remote.run(dev, d["game_dir"], att["run_cmd"], ev_dir, timeout=a.timeout)
    att.update({"level": res["level"], "tested_on_device": True, "device": d["probe"].get("model"),
                "device_os": d["probe"].get("os"), "result": res, "when": time.strftime("%Y-%m-%d %H:%M:%S")})
    _save_run(path, run)
    return dict(res, attempt=att["n"], backend=att["backend"], variant=att["variant"], run_file=path)


def _auto(a):
    """Generate -> install -> open -> read -> fix, until there is an image, the automatic fixes of
    every backend are exhausted, or the attempt limit is hit. An image is not "playable": a person confirms that."""
    from . import fixes, remote
    r = an.analyze(a.apk)
    tools = bk.load_tools(dict(x.split("=", 1) for x in a.tool))
    cands = bk.candidates(r, tools)
    if not cands:
        raise ValueError("no route for this APK: %s" % "; ".join(f["message"] for f in r["flags"] if f["level"] == "blocker")
                         or r["engine"]["id"])
    dev = _device(a)
    probe = remote.probe(dev)
    title, slug = _titles(a, r)
    user = {k: _knob_value(k, v) for k, v in (x.split("=", 1) for x in a.set)}
    os.makedirs(a.out, exist_ok=True)
    run_file = os.path.join(a.out, "apkport-auto.json")
    run = {"tool": "apkport", "schema": 1, "apk": os.path.abspath(a.apk), "identity": r.get("identity"),
           "engine": r["engine"]["id"], "unity": r.get("unity"), "device": probe, "candidates": cands,
           "attempts": [], "suggestions": [], "outcome": None}
    apks = _apk_files(a.apk, r)
    for cand in cands:
        if not cand["available"]:
            run["attempts"].append({"backend": cand["backend"], "variant": cand["variant"], "skipped": "tool %s missing" % cand["tool"]})
            continue
        knobs, applied, sug = fixes.proactive(r, cand["backend"], probe)
        knobs = fixes.merge(knobs, user)
        run["suggestions"] += [dict(s, backend=cand["backend"]) for s in sug]
        while len([x for x in run["attempts"] if "n" in x]) < a.max_attempts:
            n = len([x for x in run["attempts"] if "n" in x]) + 1
            out_n = os.path.join(a.out, "tentativa-%d" % n)
            try:
                gen = _gen_one(r, cand, a.apk, out_n, title, slug, knobs, tools, a.targets, a.dev, a.device)
            except NotImplementedError as e:
                run["attempts"].append({"backend": cand["backend"], "variant": cand["variant"], "skipped": str(e)})
                break
            d = remote.deploy(dev, gen, apks, data_dir=gen.get("data_dir"), force=a.force)
            res = remote.run(dev, d["game_dir"], gen["run_cmd"], os.path.join(out_n, "evidencias"), timeout=a.timeout)
            with open(res["log"], encoding="utf-8", errors="replace") as f:
                log_text = f.read()
            auto_fix, sug = fixes.diagnose(log_text, res, cand["backend"], applied)
            att = {"n": n, "backend": cand["backend"], "variant": cand["variant"], "knobs": knobs, "fixes_applied": list(applied),
                   "level": res["level"], "result": res, "next_fixes": [x["id"] for x in auto_fix],
                   "suggestions": sug, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
            run["attempts"].append(att)
            run["suggestions"] += [dict(s, backend=cand["backend"], attempt=n) for s in sug]
            _save_run(run_file, run)
            if res["level"] == "imagem":
                run["outcome"] = {"level": "imagem", "attempt": n, "backend": cand["backend"], "variant": cand["variant"],
                                  "knobs": knobs, "port_dir": gen["port_dir"],
                                  "next": "check the screenshots; if it is the game (and not the setup screen), test menu and gameplay"}
                _save_run(run_file, run)
                return dict(run, run_file=run_file)
            if not auto_fix:
                break
            for fx in auto_fix:
                knobs = fixes.merge(knobs, fx["set"])
                applied.append(fx["id"])
    run["outcome"] = {"level": max((x.get("level") for x in run["attempts"] if x.get("level")),
                                   key=["nao-abriu", "sem-imagem", "caiu", "imagem"].index, default="none"),
                      "next": "no automatic fix worked: see the suggestions and the log of the last attempt"}
    _save_run(run_file, run)
    return dict(run, run_file=run_file)


def _t_auto(o):
    L = ["%s (%s) -> result: %s" % (o["identity"] and o["identity"].get("package"), o["engine"], o["outcome"]["level"])]
    for x in o["attempts"]:
        if "n" not in x:
            L.append("  - %s:%s skipped (%s)" % (x["backend"], x["variant"], x["skipped"]))
            continue
        res = x["result"]
        L.append("  %d. %s:%s settings=%s -> %s%s, peak %s MB" % (
            x["n"], x["backend"], x["variant"], json.dumps(x["knobs"], ensure_ascii=False), x["level"],
            (" (ended at %ss)" % res["died_at"]) if res.get("died_at") is not None else "", res.get("peak_rss_mb")))
        L += ["       capture %ss: %s" % (s["t"], s.get("png") or s.get("result")) for s in res["shots"]]
        if x["next_fixes"]:
            L.append("       next: " + ", ".join(x["next_fixes"]))
    seen = set()
    for s in o["suggestions"]:
        if s["id"] not in seen:
            seen.add(s["id"])
            L.append("  suggestion [%s]: %s" % (s["id"], s["suggest"]))
    L.append("  " + o["outcome"]["next"])
    L.append("  record: " + o["run_file"])
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="apkport", description=__doc__)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def cmd(name, help_):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--json", action="store_true", help="JSON output (for agents)")
        return p

    p = cmd("analyze", "read-only inventory of the APK/XAPK")
    p.add_argument("apk"); p.add_argument("--fast", action="store_true", help="do not read ELF/dex")
    p = cmd("plan", "route, steps, blockers and settings for a console")
    p.add_argument("apk"); p.add_argument("--device", default="generic")
    p.add_argument("--backend-dir", action="append", default=[], metavar="NAME=DIR",
                   help="e.g.: portmaster-unity=~/src/portmaster-unity")
    p = cmd("scaffold", "generate the port in the PortMaster layout")
    p.add_argument("apk"); p.add_argument("--out", required=True); p.add_argument("--name"); p.add_argument("--title")
    p.add_argument("--device", default="generic"); p.add_argument("--porter", default="apkport")
    p.add_argument("--runtime-dir", help="folder with the runtime binaries to copy into <port>/runtime/")
    p.add_argument("--force", action="store_true", help="overwrite an existing port folder (never bypasses blockers)")
    p = cmd("backends", "backends that apply to an APK, in order of attempt, and whether the tools are installed")
    p.add_argument("apk", nargs="?"); p.add_argument("--tool", action="append", default=[], metavar="NAME=DIR")
    p = cmd("generate", "generate the port with the best available backend (portgen, pmunity or the apkport scaffold)")
    p.add_argument("apk"); p.add_argument("--out", required=True); p.add_argument("--name", help="port folder (slug)")
    p.add_argument("--title", help="name in the menu"); p.add_argument("--backend", default="auto", help="auto or backend[:variant]")
    p.add_argument("--tool", action="append", default=[], metavar="NAME=DIR", help="e.g.: portgen=/path/to/portgen")
    p.add_argument("--set", action="append", default=[], metavar="SETTING=VALUE",
                   help="backend setting (see `apkport backends`): fps=60, zram=900, swap_ab=1, flag_files=lowmem+cursor")
    p.add_argument("--targets", default="rg52", help="portgen: rg52, rg43, r36s"); p.add_argument("--device", default="generic")
    p.add_argument("--runtime-dir"); p.add_argument("--dev", help="studio (goes into the README/NOTICE)")
    def ssh_args(p):
        p.add_argument("--device-ssh", required=True, metavar="[USER@]IP", help="console over SSH (default user: ark)")
        p.add_argument("--password", help="SSH password (or APKPORT_SSH_PASS; needs sshpass)")

    p = cmd("probe", "read the console over SSH: model, system, RAM, armhf, glibc, ffmpeg, ports folder")
    ssh_args(p)
    p = cmd("try", "install the last attempt on the console, open it, capture the screen and record the level")
    p.add_argument("run", help="apkport-run.json or the generated folder"); ssh_args(p)
    p.add_argument("--timeout", type=int, default=180, help="seconds to run (the first APK setup can take a while)")
    p.add_argument("--force", action="store_true", help="accept overwriting a console folder that apkport did not create")
    p = cmd("auto", "generate, install, open and fix on its own, backend by backend, until there is an image or it runs out of known fixes")
    p.add_argument("apk"); p.add_argument("--out", required=True); ssh_args(p)
    p.add_argument("--name"); p.add_argument("--title"); p.add_argument("--dev")
    p.add_argument("--tool", action="append", default=[], metavar="NAME=DIR")
    p.add_argument("--set", action="append", default=[], metavar="SETTING=VALUE", help="initial settings (added to those from the catalog)")
    p.add_argument("--targets", default="rg52"); p.add_argument("--device", default="generic")
    p.add_argument("--timeout", type=int, default=240, help="seconds per attempt")
    p.add_argument("--max-attempts", type=int, default=6)
    p.add_argument("--force", action="store_true")
    p = cmd("config", "read/change a port's conf/apkport.ini")
    p.add_argument("port_dir"); p.add_argument("set", nargs="*", metavar="section.key=value")
    p = cmd("validate", "check the port against the PortMaster rules and audit ELF/scripts")
    p.add_argument("port_dir")
    p = cmd("pack", "generate <portname>.zip (without game files)")
    p.add_argument("port_dir"); p.add_argument("--out"); p.add_argument("--force", action="store_true", help="pack despite validation errors (never with game files inside)")
    p = cmd("doctor", "diagnose a log.txt / patchlog.txt")
    p.add_argument("log"); p.add_argument("--symptom", action="append", default=[],
                                          help="symptom seen on the device: " + ", ".join(sorted(doc.SYMPTOMS)))
    cmd("devices", "console profiles")
    cmd("routes", "routes/backends and what each setting does on each")
    a = ap.parse_args(argv)

    try:
        if a.cmd == "analyze":
            _out(a, an.analyze(a.apk, deep=not a.fast), _t_analyze)
        elif a.cmd == "plan":
            bd = dict(x.split("=", 1) for x in a.backend_dir)
            _out(a, pl.make_plan(an.analyze(a.apk), a.device, bd), _t_plan)
        elif a.cmd == "scaffold":
            r = an.analyze(a.apk)
            p_ = pl.make_plan(r, a.device)
            res = pt.scaffold(r, p_, a.out, a.name, a.title, a.porter, a.runtime_dir, a.force)
            _out(a, res, lambda o: "port created in %s (route %s)\nmissing from runtime: %s\nTo do:\n%s" % (
                o["port_dir"], o["route"], ", ".join(o["runtime_missing"]) or "nothing",
                "\n".join("  - [%s] %s" % (t["id"], t["do"]) for t in o["todo"])))
        elif a.cmd == "backends":
            tools = bk.load_tools(dict(x.split("=", 1) for x in a.tool))
            obj = {"tools": tools, "knobs": bk.KNOBS}
            if a.apk:
                obj["candidates"] = bk.candidates(an.analyze(a.apk), tools)
            _out(a, obj, lambda o: "\n".join(
                ["tools: " + (", ".join("%s=%s%s" % (k, v["path"], "" if v["ok"] else " (NOT FOUND)")
                                              for k, v in o["tools"].items()) or "none configured")] +
                ["%d. %s:%s  %s%s" % (i, c["backend"], c["variant"], c["why"],
                                      "" if c["available"] else "  [tool %s missing]" % c["tool"])
                 for i, c in enumerate(o.get("candidates", []), 1)]))
        elif a.cmd == "generate":
            _out(a, _generate(a), lambda o: "port generated by %s:%s in %s\n%s" % (
                o["backend"], o["variant"], o["port_dir"],
                "\n".join("  PROBLEM: " + x for x in o.get("problems", [])) or "  no problems in the check"))
        elif a.cmd == "probe":
            from . import remote
            _out(a, remote.probe(_device(a)), lambda o: "\n".join("%s=%s" % kv for kv in o.items() if not kv[0].startswith("_")))
        elif a.cmd == "try":
            _out(a, _try(a), lambda o: "attempt %d (%s:%s): level %s in %ss%s\n  peak RSS %s MB, minimum free memory %s MB\n%s\n  log: %s" % (
                o["attempt"], o["backend"], o["variant"], o["level"], o["elapsed"],
                (", process ended at %ss (code %s)" % (o["died_at"], o["exit"])) if o["died_at"] is not None else "",
                o["peak_rss_mb"], o["min_mem_avail_mb"],
                "\n".join("  capture %ss: %s %s" % (s["t"], s.get("png") or s.get("result"), s.get("stats") or "")
                          for s in o["shots"]) or "  no captures", o["log"]))
        elif a.cmd == "auto":
            _out(a, _auto(a), _t_auto)
        elif a.cmd == "config":
            pairs = dict(x.split("=", 1) for x in a.set)
            c = pt.config_set(a.port_dir, pairs) if pairs else pt.config_get(a.port_dir)
            _out(a, c, lambda o: "\n".join("%s = %s" % kv for kv in o.items()))
        elif a.cmd == "validate":
            v = pt.validate(a.port_dir)
            _out(a, v, lambda o: "%s: %d errors, %d warnings\n%s" % (
                "OK" if o["ok"] else "FAILED", o["errors"], o["warnings"],
                "\n".join("  [%s] %s: %s" % (i["level"], i["code"], i["message"]) for i in o["issues"])))
            return 0 if v["ok"] else 2
        elif a.cmd == "pack":
            _out(a, pt.pack(a.port_dir, a.out, a.force), lambda o: "%s (%d files, %d KB)" % (o["zip"], o["files"], o["size_kb"]))
        elif a.cmd == "doctor":
            with open(a.log, encoding="utf-8", errors="replace") as f:
                d = doc.diagnose(f.read(), a.symptom)
            _out(a, d, lambda o: "\n".join(
                ["environment: %s" % o["environment"]] +
                ["\n[%s] x%s (linha %s) %s\n   ex.: %s%s\n%s" % (
                    f["code"], f.get("count", "-"), f.get("first_line", "-"), f["cause"],
                    (f.get("evidence") or ["(reported symptom)"])[0],
                    ("\n   items: " + ", ".join(f["details"])) if f.get("details") else "",
                    "\n".join("   -> " + x for x in f["fixes"])) for f in o["findings"] + o["symptoms"]] +
                ["\nsummary: " + o["summary"]]))
        elif a.cmd == "devices":
            _out(a, pl.devices(), lambda o: "\n".join(
                "%-8s %s | %s | %s" % (k, v.get("cpu", ""), v.get("gpu", ""), ", ".join(v.get("panels", []))) for k, v in o["profiles"].items()))
        elif a.cmd == "routes":
            _out(a, pl.routes(), lambda o: "\n".join(
                ["%-12s %-26s effort=%s\n    %s" % (k, v.get("backend"), v.get("effort"), v.get("summary")) for k, v in o["routes"].items()] +
                ["", "engine -> route: " + ", ".join("%s=%s" % kv for kv in o["engine_to_route"].items())]))
    except (ValueError, KeyError, RuntimeError, OSError, NotImplementedError) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else str(e)
        if a.json:
            json.dump({"error": str(msg), "type": type(e).__name__}, sys.stdout, ensure_ascii=False)
            sys.stdout.write("\n")
        else:
            sys.stderr.write("error: %s\n" % msg)
        return 1
    return 0
