# Shared diagnostics for Claude Code

Python 3.8+, standard library. `probe`, `collect` and `profile` run on the device's Linux; `report` and `compare` also run on Windows. `perf` is optional. No command connects over SSH, starts/stops games, or changes services, clocks, permissions or sysctls. Capture directories must be new: nothing is overwritten automatically.

## First use

In Claude Code opened in `<kit>`, invoke `/ports` or `/darkos-aislpc` (restart the session if the installation does not show up). `CLAUDE.md` points to both skills. In another workspace they are not global; copy the skills **together with** `tools/handheld` and adjust the references to the knowledge base, or work from this workspace.

For a new task, copy `STATUS.template.md` to the project's `STATUS.md` and fill in only confirmed data. Do not copy the whole history into the context. The historical `Claude-contexto` package was preserved.

## Collection on the device

Copy `handheld.py` to a working folder on the console using your already-configured SSH access. Do not embed passwords in commands. Identify the game's **real PID**, not the launcher or `gptokeyb`, and run on the console:

```sh
python3 handheld.py probe > probe.json
python3 handheld.py collect --pid 1234 --seconds 45 --interval 1 \
  --scene "save A, opening combat, 20s warm-up" \
  --config "backend X; 960x540; low; 30fps cap" --out capture-a
```

Replace 1234 with the measured PID. The command occupies the terminal for the requested duration; run it once and wait, without frequent polling by the model. Interrupting with Ctrl+C finalizes the summary and leaves the game intact. A process that exits or reuses its PID ends the collection. Short-lived threads may escape sampling. Only the chosen PID is measured, not its children; multi-process games need separate captures.

Files:
- `metadata.json`: device, scene/configuration, identity and SHA256 of the executable.
- `samples.jsonl`: complete samples; do not load all of it into the conversation.
- `summary.json`: CPU per TID, memory, sensors, I/O, faults and limitations.

Read `summary.json` first. Average process CPU uses deltas of CPU/monotonic time; 100% equals one core, not the whole SoC. The per-thread ranking uses observed CPU time; it does not necessarily add up to the process. Denied I/O and missing sensors do not become zero. Temperatures are per zone with its name, without assuming every zone is the CPU. Frequencies are those reported by sysfs and do not prove effective clock or throttling.

## Locating functions

```sh
python3 handheld.py profile --pid 1234 --seconds 20 --out profile-a
# Then, if unwind support and suitable symbols exist:
python3 handheld.py profile --pid 1234 --tid 1235 --seconds 20 \
  --call-graph dwarf --out profile-thread
perf report --stdio --no-children -i profile-a/perf.data > profile-a/report.txt
```

The default is the `cpu-clock` software event, 49 Hz, no stacks: a modest first capture of IPs. `--event cycles` requires an available event. `--call-graph fp` depends on frame pointers; `dwarf` requires support and generates more data. Analyze `perf.log` for losses/errors; a zero exit code alone does not prove a useful profile. `profile` preserves maps, command and target identification, without copying game data. `perf` may be missing, be a wrapper with no binary for the kernel, or lack permission. In that case the failure is explicit; the script does not use sudo or change `perf_event_paranoid`.

`perf.data` requires compatible tools/symbols for analysis. Android libraries mapped by custom loaders and JIT code may not symbolize automatically. Keep the matching build-id/symbols separately. Time spent with a thread asleep does not appear as on-CPU samples; investigate waiting with instrumentation or a specific scheduling capture.

## Frames and comparison

This collector **does not measure frames/GPU automatically**. An instrumented loader can produce a CSV with a `frame_ms` column (positive interval in milliseconds). Record whether the interval measures the loop, submission or presentation; those points are not equivalent. Example input file:

```csv
frame_ms
33.3
34.1
```

On the console or PC:

```sh
python handheld.py report capture-a --frames frames.csv --out capture-a/summary-frames.json
python handheld.py compare capture-a/summary-frames.json capture-b/summary-frames.json
```

Without frames, `compare capture-a capture-b` compares CPU and duration. The command does not declare an improvement automatically. Changes of firmware, scene, configuration or hash produce warnings. Even without warnings, the user must ensure the same physical unit, scene and conditions. Compare p95/p99 frame time, repeat runs and check visuals/audio/controls. Also compare collection on/off to estimate overhead. Capture warm-up separately; do not mix startup and combat.

## Efficient use by Claude

1. Read STATUS + the applicable skill; select the scene/success criterion.
2. Collect a reference and read the summary.
3. If CPU points to a hot thread, capture a profile of that thread; if there is waiting, choose other instrumentation.
4. State a hypothesis and the expected result, change one variable and repeat.
5. Update STATUS with the evidence and the next test. Do not re-read whole logs or repeat discarded hypotheses without reason.

Profiles, maps, process names and paths can reveal local data. Keep the captures in the project and review them before publishing. Do not include game files in the diagnostics package.

## Validation and limits

Run `python -m unittest discover -s tools/handheld/tests -v` at the workspace root. The `/proc` integration test runs only on Linux. Local/WSL tests do not prove compatibility with ARM, Mali sensors, visual quality, perf permissions or overhead on the console. Those items require testing on an RG52 Mini/RG43H/RG43V.

Initial validation on 2026-11-28: 11 tests passed on WSL x86_64, including a real capture of a test process and offline reading of the report. On Windows 8 tests passed, with 3 Linux-only tests skipped. Both skills passed structural validation. `perf` is absent on WSL: absence and a simulated failure were tested, but a real function capture was not. No console was accessed in this installation.

Automatic hooks were not installed: in this first version collection is explicit to avoid unexpected overhead on every edit. Internal loader instrumentation and GPU counters depend on the real backend/driver and are next steps per project.
