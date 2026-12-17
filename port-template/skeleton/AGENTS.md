# {{NAME}} — instructions for agents

Knowledge base hub: `{{WORKSPACE}}`. If you have not read it yet, read `{{WORKSPACE}}/AGENTS.md` (rules and recipes).
Reply in the user's language.

## The port
- Game / version / store:
- Engine and build (e.g. Unity 2019.4 Mono, GameMaker VM):
- Route (see `{{WORKSPACE}}/port-knowledge/ROUTES.md`):
- Target console:
- Where the game data lives (never distribute):

## Resuming
1. Read `STATUS.md` (state, evidence, next test).
2. Known symptom? `{{WORKSPACE}}/port-knowledge/INDEX.md`.
3. Testing on the console: `{{WORKSPACE}}/port-knowledge/DEVICE-TESTING.md`.

## Files in this folder
| Path | Contents |
|---|---|
| `STATUS.md` | short current state |
| `experiments/` | one record per relevant experiment |
| `src/`, `scripts/` | the port's code and scripts |
| `captures/`, `gamedata/`, `build/`, `dist/` | local, outside Git |

## When finished
Before handing over: record in `STATUS.md` whether the presentation rotates on a portrait panel (RG52 720x1280) and how the launcher
handles it (`{{WORKSPACE}}/port-knowledge/entries/delivery-package-checklist.md`, item "Panel orientation").

Update `STATUS.md`, the port's line in `{{WORKSPACE}}/port-knowledge/PORTS.md` and, if the lesson serves another game,
an entry in `{{WORKSPACE}}/port-knowledge/entries/`.
