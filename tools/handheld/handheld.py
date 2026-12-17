#!/usr/bin/env python3
"""Local Linux telemetry, offline reports and explicit perf captures. Python 3.8+."""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time


def read(path):
    try:
        return Path(path).read_text(errors="replace").strip()
    except (OSError, ValueError):
        return None


def number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def fields(path):
    result = {}
    for line in (read(path) or "").splitlines():
        key, sep, value = line.partition(":")
        if sep:
            result[key] = value.strip()
    return result


def proc_stat(text):
    if not text:
        return None
    left, right = text.find("("), text.rfind(")")
    parts = text[right + 2:].split()
    try:
        return {"name": text[left + 1:right], "state": parts[0],
                "ticks": int(parts[11]) + int(parts[12]),
                "start_ticks": int(parts[19]), "minor_faults": int(parts[7]),
                "major_faults": int(parts[9]), "last_cpu": int(parts[36])}
    except (IndexError, ValueError):
        return None


def pid_stat(pid):
    return proc_stat(read("/proc/{}/stat".format(pid)))


def linux():
    if sys.platform != "linux":
        raise ValueError("Run probe/collect/profile on the console's Linux (or WSL for local testing).")


def sensors():
    frequencies, temperatures = {}, {}
    for path in Path("/sys/devices/system/cpu/cpufreq").glob("policy*"):
        frequencies[path.name] = {key: (read(path / key) if key == "scaling_governor"
                                       else number(read(path / key))) for key in
                                  ("scaling_cur_freq", "scaling_min_freq", "scaling_max_freq", "scaling_governor")}
    for path in Path("/sys/class/thermal").glob("thermal_zone*"):
        raw = number(read(path / "temp"))
        temperatures[path.name] = {"type": read(path / "type"),
                                   "celsius": raw / 1000.0 if raw is not None else None}
    return {"cpufreq_khz": frequencies, "thermal": temperatures}


def probe():
    linux()
    return {"schema": 1, "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "kernel": platform.release(), "architecture": platform.machine(),
            "hostname": platform.node(), "libc": list(platform.libc_ver()),
            "os_release": read("/etc/os-release"),
            "device_tree_model": (read("/proc/device-tree/model") or "").rstrip("\x00") or None,
            "logical_cpus": os.cpu_count(), "clock_ticks": os.sysconf("SC_CLK_TCK"),
            "meminfo": fields("/proc/meminfo"), "sensors": sensors(),
            "capabilities": {"perf_path": shutil.which("perf"),
                             "perf_event_paranoid": read("/proc/sys/kernel/perf_event_paranoid"),
                             "perf_capture_tested": False,
                             "gpu_metrics": None, "frame_metrics": None},
            "limitations": ["Physical model/revision and logical panel require confirmation.",
                            "The presence of perf does not prove permission, PMU or unwinding.",
                            "GPU and frames are not collected automatically."]}


def identity(pid):
    stat = pid_stat(pid)
    if not stat:
        raise ValueError("PID missing or /proc inaccessible: {}".format(pid))
    exe = None
    digest = None
    try:
        exe = os.readlink("/proc/{}/exe".format(pid))
        hasher = hashlib.sha256()
        with open("/proc/{}/exe".format(pid), "rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                hasher.update(chunk)
        digest = hasher.hexdigest()
    except OSError:
        pass
    return {"pid": pid, "start_ticks": stat["start_ticks"], "name": stat["name"],
            "exe": exe, "exe_sha256": digest}


def snapshot(pid):
    process = pid_stat(pid)
    if process is None:
        return None
    threads = {}
    for path in Path("/proc/{}/task".format(pid)).glob("*"):
        stat = proc_stat(read(path / "stat"))
        if stat:
            status = fields(path / "status")
            stat["voluntary_switches"] = number(status.get("voluntary_ctxt_switches"))
            stat["involuntary_switches"] = number(status.get("nonvoluntary_ctxt_switches"))
            threads[path.name] = stat
    status = fields("/proc/{}/status".format(pid))
    return {"monotonic": time.monotonic(), "process": process, "threads": threads,
            "memory_kib": {key: number(status.get(key, "").split(" ")[0])
                           for key in ("VmRSS", "VmSwap", "VmSize")},
            "io": {key: number(val) for key, val in fields("/proc/{}/io".format(pid)).items()},
            "sensors": sensors()}


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def new_dir(path):
    target = Path(path)
    target.mkdir(parents=True, exist_ok=False)
    return target


def delta(new, old):
    if new is None or old is None or new < old:
        return None
    return new - old


def stats(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    def percentile(p):
        index = (len(values) - 1) * p
        lo = int(index)
        hi = min(lo + 1, len(values) - 1)
        return values[lo] + (values[hi] - values[lo]) * (index - lo)
    return {"count": len(values), "min": values[0], "mean": statistics.mean(values),
            "p50": percentile(.5), "p95": percentile(.95), "p99": percentile(.99), "max": values[-1]}


def frame_stats(path):
    if path is None:
        return None
    with open(path, newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if "frame_ms" not in (reader.fieldnames or []):
            raise ValueError("The frames CSV needs a frame_ms column.")
        values = [float(row["frame_ms"]) for row in reader]
    if not values or any(not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("frame_ms must contain positive finite values.")
    result = stats(values)
    result["source"] = str(path)
    result["fps_from_mean_interval"] = 1000.0 / result["mean"]
    result["meaning"] = "Intervals supplied externally; measurement point and image not verified."
    return result


def summarize(meta, samples, frames=None):
    ticks = meta["device"]["clock_ticks"]
    groups, cpu_values = {}, []
    elapsed = 0.0
    process_ticks = 0
    totals = {"minor_faults": 0, "major_faults": 0}
    io_totals = {}
    for old, new in zip(samples, samples[1:]):
        dt = new["monotonic"] - old["monotonic"]
        if dt <= 0 or new["process"]["start_ticks"] != old["process"]["start_ticks"]:
            continue
        change = delta(new["process"]["ticks"], old["process"]["ticks"])
        if change is None:
            continue
        elapsed += dt
        process_ticks += change
        cpu_values.append(100.0 * change / ticks / dt)
        for key in totals:
            totals[key] += delta(new["process"][key], old["process"][key]) or 0
        for key in new["io"]:
            value = delta(new["io"][key], old["io"].get(key))
            if value is not None:
                io_totals[key] = io_totals.get(key, 0) + value
        for tid, current in new["threads"].items():
            previous = old["threads"].get(tid)
            if not previous or previous["start_ticks"] != current["start_ticks"]:
                continue
            spent = delta(current["ticks"], previous["ticks"])
            if spent is None:
                continue
            key = (tid, current["start_ticks"])
            item = groups.setdefault(key, {"tid": int(tid), "start_ticks": key[1], "name": current["name"],
                                           "cpu_seconds": 0.0, "observed_seconds": 0.0,
                                           "peak_cpu_percent": 0.0, "voluntary_switches": None,
                                           "involuntary_switches": None})
            item["cpu_seconds"] += spent / ticks
            item["observed_seconds"] += dt
            item["peak_cpu_percent"] = max(item["peak_cpu_percent"], 100.0 * spent / ticks / dt)
            for key in ("voluntary_switches", "involuntary_switches"):
                value = delta(current.get(key), previous.get(key))
                if value is not None:
                    item[key] = (item[key] or 0) + value
    for item in groups.values():
        item["cpu_percent_of_capture"] = 100 * item["cpu_seconds"] / elapsed if elapsed else None
        item["cpu_percent_while_observed"] = 100 * item["cpu_seconds"] / item["observed_seconds"]
    threads = sorted(groups.values(), key=lambda item: item["cpu_seconds"], reverse=True)
    sensor_values = {}
    for sample in samples:
        for name, info in sample["sensors"]["thermal"].items():
            sensor_values.setdefault("thermal/" + name + "/" + str(info["type"]), []).append(info["celsius"])
        for name, info in sample["sensors"]["cpufreq_khz"].items():
            sensor_values.setdefault("cpufreq_khz/" + name, []).append(info["scaling_cur_freq"])
    limitations = ["100% CPU = one logical core; it is not a percentage of total capacity.",
                   "CPU does not identify a function, GPU wait, the cause of slowness or the real image.",
                   "Short-lived threads between samples may not appear; per-thread coverage is partial.",
                   "The hash identifies the executable, not all libraries/assets/configurations.",
                   "Collection overhead and scene repeatability need verification."]
    if len(samples) < 2:
        limitations.append("Not enough samples to compute utilization.")
    return {"schema": 1, "kind": "telemetry", "scene": meta["scene"], "config": meta["config"],
            "device": {key: meta["device"].get(key) for key in ("hostname", "kernel", "architecture", "device_tree_model")},
            "target": meta["target"], "termination": meta.get("termination"),
            "duration_seconds": elapsed, "sample_count": len(samples),
            "cpu_percent_mean": 100 * process_ticks / ticks / elapsed if elapsed else None,
            "cpu_percent_intervals": stats(cpu_values), "top_threads": threads[:15],
            "thread_identities_observed": len(threads), "fault_deltas": totals if elapsed else None,
            "io_deltas": io_totals or None,
            "memory_kib": {key: stats(s["memory_kib"].get(key) for s in samples)
                           for key in ("VmRSS", "VmSwap", "VmSize")},
            "sensors": {key: stats(value) for key, value in sensor_values.items()},
            "frames": frames, "gpu": None, "limitations": limitations}


def collect(args):
    linux()
    target = identity(args.pid)
    device = probe()
    output = new_dir(args.out)
    meta = {"schema": 1, "device": device, "target": target, "scene": args.scene,
            "config": args.config, "requested_seconds": args.seconds, "interval": args.interval,
            "termination": "duration"}
    dump(output / "metadata.json", meta)
    samples = []
    start = time.monotonic()
    try:
        with (output / "samples.jsonl").open("w", encoding="utf-8") as stream:
            while True:
                sample = snapshot(args.pid)
                if sample is None or sample["process"]["start_ticks"] != target["start_ticks"]:
                    meta["termination"] = "target_exited_or_replaced"
                    break
                samples.append(sample)
                stream.write(json.dumps(sample, ensure_ascii=False) + "\n")
                stream.flush()
                remaining = args.seconds - (time.monotonic() - start)
                if remaining <= 0:
                    break
                time.sleep(min(args.interval, remaining))
    except KeyboardInterrupt:
        meta["termination"] = "interrupted"
    dump(output / "metadata.json", meta)
    result = summarize(meta, samples)
    dump(output / "summary.json", result)
    return {"out": str(output), "summary": str(output / "summary.json"),
            "samples": len(samples), "termination": meta["termination"]}


def report(args):
    source = Path(args.capture)
    meta = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
    with (source / "samples.jsonl").open(encoding="utf-8") as stream:
        samples = [json.loads(line) for line in stream if line.strip()]
    result = summarize(meta, samples, frame_stats(args.frames))
    if args.out:
        dump(args.out, result)
    return result


def load_summary(path):
    path = Path(path)
    if path.is_dir():
        path = path / "summary.json"
    return json.loads(path.read_text(encoding="utf-8"))


def compare(args):
    before, after = load_summary(args.before), load_summary(args.after)
    warnings = []
    for key in ("device", "scene", "config"):
        if before.get(key) != after.get(key):
            warnings.append("Difference in {}: check comparability and the intended change.".format(key))
    hashes = [item.get("target", {}).get("exe_sha256") for item in (before, after)]
    if None in hashes or hashes[0] != hashes[1]:
        warnings.append("Different executables or missing hash; document the change.")
    metrics = {}
    for key in ("cpu_percent_mean", "duration_seconds"):
        a, b = before.get(key), after.get(key)
        metrics[key] = {"before": a, "after": b, "delta": b - a if a is not None and b is not None else None}
    for key in ("mean", "p95", "p99"):
        a, b = (before.get("frames") or {}).get(key), (after.get("frames") or {}).get(key)
        metrics["frame_ms_" + key] = {"before": a, "after": b, "delta": b - a if a is not None and b is not None else None}
    warnings.append("Descriptive comparison: does not prove gain, causality or visual equivalence; repeat the scene.")
    return {"metrics": metrics, "warnings": warnings}


def profile(args):
    linux()
    perf = shutil.which("perf")
    if not perf:
        raise ValueError("perf is missing. Use collect; install a compatible build only as a separate task.")
    target = identity(args.pid)
    if args.tid is not None and not Path("/proc/{}/task/{}".format(args.pid, args.tid)).exists():
        raise ValueError("TID does not belong to the given PID.")
    output = new_dir(args.out).resolve()
    command = [perf, "record", "-o", str(output / "perf.data"), "-e", args.event,
               "-F", str(args.frequency)]
    if args.call_graph != "none":
        command += ["--call-graph", args.call_graph]
    command += ["-t" if args.tid else "-p", str(args.tid or args.pid), "--", "sleep", str(args.seconds)]
    maps = read("/proc/{}/maps".format(args.pid))
    if maps is not None:
        (output / "maps.txt").write_text(maps + "\n", encoding="utf-8")
    meta = {"schema": 1, "device": probe(), "target": target, "command": command,
            "limitations": ["On-CPU samples; they do not directly measure blocked time.",
                            "Maps and the executable do not guarantee symbolization of Android/JIT loaders.",
                            "perf.data and maps may contain private paths/data: do not publish automatically."]}
    dump(output / "metadata.json", meta)
    with (output / "perf.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = proc.wait(timeout=args.seconds + 15)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            code = -1
    meta["returncode"] = code
    current = pid_stat(args.pid)
    meta["same_target_at_end"] = current is not None and current["start_ticks"] == target["start_ticks"]
    dump(output / "metadata.json", meta)
    if code:
        raise ValueError("perf failed ({}); see {}. Permissions/settings were not changed.".format(code, output / "perf.log"))
    return {"out": str(output), "perf_data": str(output / "perf.data"),
            "same_target_at_end": meta["same_target_at_end"],
            "next": "perf report --stdio --no-children -i <perf.data>; check lost samples and symbols in perf.log"}


def bounded(low, high, integer=False):
    def parse(text):
        value = int(text) if integer else float(text)
        if not math.isfinite(value) or not low <= value <= high:
            raise argparse.ArgumentTypeError("Value must be between {} and {}".format(low, high))
        return value
    return parse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("probe", help="Read-only Linux inventory, JSON on stdout")
    item = sub.add_parser("collect", help="Lightweight collection, without starting/stopping the game")
    item.add_argument("--pid", type=bounded(1, 2**31 - 1, True), required=True)
    item.add_argument("--out", required=True)
    item.add_argument("--seconds", type=bounded(1, 3600), default=30)
    item.add_argument("--interval", type=bounded(.1, 60), default=1)
    item.add_argument("--scene", required=True)
    item.add_argument("--config", default="not provided")
    item = sub.add_parser("report", help="Offline summary; accepts an external frames CSV")
    item.add_argument("capture")
    item.add_argument("--frames")
    item.add_argument("--out")
    item = sub.add_parser("compare", help="Descriptive comparison of two summaries")
    item.add_argument("before")
    item.add_argument("after")
    item = sub.add_parser("profile", help="Explicit perf capture, without changing permissions")
    item.add_argument("--pid", type=bounded(1, 2**31 - 1, True), required=True)
    item.add_argument("--tid", type=bounded(1, 2**31 - 1, True))
    item.add_argument("--out", required=True)
    item.add_argument("--seconds", type=bounded(1, 300), default=20)
    item.add_argument("--frequency", type=bounded(1, 199, True), default=49)
    item.add_argument("--event", choices=("cpu-clock", "cycles"), default="cpu-clock")
    item.add_argument("--call-graph", choices=("none", "fp", "dwarf"), default="none")
    args = parser.parse_args()
    try:
        result = probe() if args.command == "probe" else globals()[args.command](args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(json.dumps({"error": str(error), "type": type(error).__name__}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
