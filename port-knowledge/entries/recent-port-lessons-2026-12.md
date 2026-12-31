# Recent port lessons (Dec 2026): pmcheck, LUT patch, GL thread, IBSHADOW, TEX_HALF, RSS

Format: **symptom → cause → fix/rule → how to detect it in another port.**
Sources: Monster Sanctuary (2026-12-29), Souldiers (2026-12-21), Valfaris (2026-12-20),
Death's Door, Blade Chimera, Apotheon analysis. Rule above all: title/menu fps and a
framebuffer screenshot are NOT validation — a gain counts only after loading, gameplay
world + HUD, controls and the physical panel check out. Never leave an unvalidated lever
applied where the user might open the game; restore known-good first.

## PortMaster Checker (pmcheck) — Monster Sanctuary

- **files.missing (the only error):** pmunity generates `<game>.md`; PortMaster requires
  `README.md`. Rename during zip assembly, before publishing.
- **sh.env-knobs:** in `port.env`, plain `export X=value` only, no environment guards —
  players launch from the menu, only the default matters.
- **legal.steam-stub:** README must declare the port answers Steam calls as a PC without
  Steam (no achievements/online) and link the stub source; name a DRM-free store first if
  one exists. With the declaration, the item drops to INFO "nothing to change".
- **readme.inst-steps:** file-acquisition instructions must be identical everywhere:
  port.json `inst`, README, `gamedata/PUT_GAME_FILES_HERE.txt`, thread post.
- **images.no-cover:** generate `cover.png` (640×480) during packaging and point
  `gameinfo.xml` at it; don't leave it as a note.
- **sh.cd-exit / template lines:** follow the launcher template literally (`cd $GAMEDIR`).
- **sh.nonstandard / sh.has-armhf / patcher.system-write:** blocks outside the template
  (glibc probe, cp15 check, muOS idle-inhibit write) need a comment in the launcher AND a
  ready PR justification naming the device problem each block fixes. Prefer
  `$DEVICE_HAS_ARMHF` from device_info.txt, keep only a glibc version probe — but test on
  target CFWs first (missing variable = false negative on old CFWs).
- **ini.empty:** a bot note is not always to apply blindly. An empty `[controls]` section
  can exist to stop gptokeyb2 text-entry (Start+D-pad-down) typing into the game; deleting
  reintroduces the bug. Keep the reason written in the file and justify in the PR.
- **Re-evaluation trigger:** a new thread message or mentioning the bot does NOT re-run the
  checker; **editing the OP does** (e.g. bump the zip date). Result after fixes:
  1 error/2 warnings/7 notes → 0/0/6, then cover.png resolved the last real note.
- **Release asset replacement:** remove+rename in one save is rejected ("name has already
  been taken"); do it in two saves to keep the same download link. Update the sha in the
  release notes or announce in-thread that testers must re-download.
- **AI disclosure:** PortMaster accepts AI-assisted ports; declare honestly in the PR
  template, keep launchers lean (verbose AI launchers are the top rejection reason), the
  human posts the testing thread and answers reviewers.

## Souldiers: nopping SetTexture breaks the LUT pass in gameplay

- **Symptom:** 75,620 `Material doesn't have a texture property '_Curve*'` errors/session
  (8/frame, log spam to SD). Nopping the 8 `SetTexture(_Curve*)` calls + `GetTexture`
  hash killed errors (27,688 → 0) and title looked fine — but gameplay world went
  white/grey with HUD only.
- **Cause:** in gameplay the URP LUT pass depends on those SetTexture calls
  (area volume/grading); title/cutscene never exercise that path. HUD is canvas, outside
  the pass, so it survives — white world + HUD is the signature.
- **Rule:** never nop texture-binding calls to silence errors without gameplay validation;
  a future LUT fix must preserve SetTexture calls. Known-good restored: original APK,
  `UA_ASPECT=16:9`, `UA_FRAME_LOCK=30` conditional on RAM ≤1126 MB. Error spam is a known
  cost; correct image wins. Also `UA_ASPECT=4:3` alone anchors the game's forced 640×360
  low in a 640×480 surface (grey bar on top) — aspect forcing doesn't fill the panel when
  the game forces its own base resolution. Lower render size gave no gain (CPU-bound):
  keep it sharp.

## Valfaris: GL thread lever = black panel, sound OK

- **Symptom:** `UA_GL_REC=thread` + pixel_lights=0 raised title fps 16.9 → 19.7, but on the
  physical panel: black screen with sound. Framebuffer screenshot looked fine.
- **Rule:** screenshot ≠ panel. A lever with a known panel defect stays off until image is
  confirmed in gameplay on the device. Don't present title-fps gains as real.

## Death's Door: IBSHADOW cannot be disabled by setting it to 0

- `DTR_IBSHADOW=0` does not disable the shadow path; the variable must be removed entirely.
  It was left adopted after title/initial-room validation despite a known HUD defect and
  the game closed at loading. Rule: env toggles may be presence-based, not value-based —
  verify off-state actually disables, and never adopt after title-only validation.

## Blade Chimera: TEX_HALF is the stable point, don't re-litigate

- Stable: `CC_TEX_HALF=1` at 640×360 (blurry fonts accepted). `TEX_HALF=0` and 960×540 were
  measured and rejected — do not reuse. Record rejected configs with numbers so they are
  not retried. Launcher closes/reopens ES (only port in the sweep that must).

## Apotheon: RSS technique worth mining

- Docs+launcher repo technique cut RSS 757 MB + 276 MB swap → 383–440 MB, swap → 0
  (heavy-area fps 12–18). Checklist pattern: measure RSS/swap/live textures/max hitch
  before/after each lever; pinned-audio and texture levers audited per game, nothing
  applied unmeasured. Per-console quality: gate reductions by RAM/device conditionals so
  weaker-console cuts never degrade RG43/RG52.
