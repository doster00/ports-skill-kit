# Port investigation and development template

Use this folder to start an Android, PC, emulation or other-backend project. The template prepares the workspace. The layout that goes to PortMaster depends on the route and will be generated or validated separately.

In PowerShell, from `<kit>`:

```powershell
python port-template/new-port.py '<ports>/my-port'
```

The command creates a new directory and writes into its `CLAUDE.md` the reference to the shared base, the telemetry tools and the `/ports` skill. If the destination already exists, choose another. To adopt the workflow in an existing port, reuse the `STATUS.md` and the experiment template below as needed, preserving the project's current files.

| Path in the created project | Purpose |
|---|---|
| `AGENTS.md` | Instructions for any agent (Codex, Claude…) and the absolute path of the hub |
| `CLAUDE.md` | Only `@AGENTS.md`, so Claude Code loads the same text |
| `STATUS.md` | Current state, latest evidence and next test |
| `experiments/` | One record per experiment worth keeping |
| `src/` and `scripts/` | The port's own code, build, launcher and diagnostics |
| `captures/` | Local raw logs and telemetry, ignored by Git |
| `gamedata/`, `build/`, `dist/` | Private inputs and local outputs, ignored by Git |

Open Claude Code in the generated folder and describe the symptom and how to reproduce it. `CLAUDE.md` points to the central skill so it can be read even when `/ports` does not show up in the session menu. In `<kit>` you can also use `/ports` and give the project path.

**How knowledge moves from one game to another.** Update `STATUS.md` with the game-specific result. If the experiment reveals a signature worth recognizing or a test that serves other ports, record the lesson in the [central base](../port-knowledge/README.md). In the next investigation, search the index by symptom, backend or device. The base keeps the lesson, the conditions and the reference to the experiment. Large logs stay at the source.

The first performance test can start from `tools/handheld/README.md`. Use the directories and hashes recorded in the experiment to compare the same scene before and after. If you move the base or copy a project to another computer, adjust `Shared base` in the generated `CLAUDE.md`.
