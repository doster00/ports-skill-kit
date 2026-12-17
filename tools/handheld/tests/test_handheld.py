import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "handheld.py"
spec = importlib.util.spec_from_file_location("handheld", SCRIPT)
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


def sample(t, ticks, start=1, thread_start=1):
    return {"monotonic": t, "process": {"ticks": ticks, "start_ticks": start,
            "minor_faults": ticks, "major_faults": 0},
            "threads": {"42": {"name": "render", "ticks": ticks, "start_ticks": thread_start,
                                  "voluntary_switches": ticks, "involuntary_switches": 0}},
            "memory_kib": {"VmRSS": 200}, "io": {}, "sensors": {"thermal": {}, "cpufreq_khz": {}}}


META = {"device": {"clock_ticks": 100}, "scene": "test", "config": "test", "target": {}}


class Reports(unittest.TestCase):
    def test_cpu_one_core_and_weighted_intervals(self):
        result = h.summarize(META, [sample(0, 0), sample(1, 100), sample(4, 100)])
        self.assertEqual(result["cpu_percent_mean"], 25)
        self.assertEqual(result["top_threads"][0]["cpu_percent_of_capture"], 25)
        self.assertIsNone(result["gpu"])
        self.assertIsNone(result["io_deltas"])
        self.assertIsNone(result["memory_kib"]["VmSwap"])

    def test_reused_tid_not_subtracted(self):
        result = h.summarize(META, [sample(0, 10), sample(1, 50, thread_start=2)])
        self.assertEqual(result["top_threads"], [])

    def test_reused_pid_not_subtracted(self):
        result = h.summarize(META, [sample(0, 10), sample(1, 50, start=2)])
        self.assertIsNone(result["cpu_percent_mean"])

    def test_single_sample_not_zero_cpu(self):
        self.assertIsNone(h.summarize(META, [sample(0, 10)])["cpu_percent_mean"])

    def test_proc_name_with_spaces_and_parentheses(self):
        parts = ["0"] * 40
        parts[0], parts[11], parts[12], parts[19], parts[36] = "R", "20", "30", "123", "2"
        result = h.proc_stat("42 (test (worker)) " + " ".join(parts))
        self.assertEqual(result["name"], "test (worker)")
        self.assertEqual(result["ticks"], 50)
        self.assertEqual(result["start_ticks"], 123)

    def test_frames_validation_and_percentiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frames.csv"
            path.write_text("frame_ms\n10\n20\n30\n", encoding="utf-8")
            result = h.frame_stats(path)
            self.assertEqual(result["p50"], 20)
            self.assertEqual(result["fps_from_mean_interval"], 50)
            path.write_text("frame_ms\nnan\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                h.frame_stats(path)

    def test_existing_capture_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                h.new_dir(tmp)

    def test_comparison_missing_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "summary.json"
            h.dump(path, h.summarize(META, [sample(0, 0), sample(1, 50)]))
            args = type("Args", (), {"before": str(path), "after": str(path)})()
            result = h.compare(args)
            self.assertEqual(result["metrics"]["cpu_percent_mean"]["delta"], 0)
            self.assertIsNone(result["metrics"]["frame_ms_p95"]["delta"])

    @unittest.skipUnless(sys.platform == "linux", "Linux profile check")
    def test_missing_perf_reports_explicit_error(self):
        with mock.patch.object(h.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "perf is missing"):
                h.profile(type("Args", (), {})())

    @unittest.skipUnless(sys.platform == "linux", "Linux profile check")
    def test_perf_failure_preserves_target_and_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "perf"
            fake.write_text("#!/bin/sh\necho 'simulated permission denial' >&2\nexit 1\n")
            fake.chmod(0o700)
            args = type("Args", (), {"pid": os.getpid(), "tid": None,
                        "out": str(Path(tmp) / "profile"), "event": "cpu-clock",
                        "frequency": 49, "call_graph": "none", "seconds": 1})()
            before = h.read("/proc/sys/kernel/perf_event_paranoid")
            with mock.patch.object(h.shutil, "which", return_value=str(fake)):
                with self.assertRaisesRegex(ValueError, "perf failed"):
                    h.profile(args)
            self.assertEqual(h.read("/proc/sys/kernel/perf_event_paranoid"), before)
            meta = json.loads((Path(args.out) / "metadata.json").read_text())
            self.assertTrue(meta["same_target_at_end"])
            self.assertEqual(meta["returncode"], 1)
            self.assertIn("simulated permission denial", (Path(args.out) / "perf.log").read_text())

    @unittest.skipUnless(sys.platform == "linux", "real /proc requires Linux")
    def test_real_capture_does_not_stop_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = subprocess.Popen([sys.executable, "-c", "while True: pass"])
            try:
                output = Path(tmp) / "capture"
                command = [sys.executable, str(SCRIPT), "collect", "--pid", str(worker.pid),
                           "--seconds", "1", "--interval", ".2", "--scene", "test", "--out", str(output)]
                result = subprocess.run(command, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                summary = json.loads((output / "summary.json").read_text())
                self.assertGreater(summary["sample_count"], 1)
                self.assertGreater(summary["cpu_percent_mean"], 0)
                self.assertIsNone(worker.poll())
                report = subprocess.run([sys.executable, str(SCRIPT), "report", str(output)],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(report.returncode, 0, report.stdout + report.stderr)
            finally:
                worker.terminate()
                worker.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
