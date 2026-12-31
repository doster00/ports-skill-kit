# Switch NVN: audren OutStatus offset, TLS stub veto, hidden 720p raster (Mighty Gunvolt Burst, 2026-12-30)

Reusable format for every finding: **symptom → cause → fix → how to detect it in another port.**
Measured on R36S (RK3326, 895 MB, 640×480) with the NextOS NVN→GLES runtime lineage
(Battle Chasers/Pipistrello). Game: Mighty Gunvolt Burst, Inti Creates "Imperial" engine,
nnSdk 17.5.4, internal 426×240. Result: boot hang → playable → ~15.5 → ~31.9 fps gameplay.

## 1. Boot hang before first present: audren Update OutStatus layout

- **Symptom:** process alive, SDK/HID/audio services open, no NVN present ever; one thread
  loops IPC replies (~196/s), main thread sleeps 5 ms forever waiting an event; audio peak 0.
  Easy to misdiagnose as appletOE/acc/aoc (user/DLC) blocking.
- **Cause:** the looping thread was audio: endpoint 51 (audren), command 4 (Update). The host
  wrote pool/voice/effect/sink OutStatus *after* the 176-byte behavior section (pools at
  `out+240`), but SDK 17.5.4 reads pools at `out+64`. `GetMemoryPoolState` never returned
  Attached=1, so the game waited forever and never reached vi/NVN.
- **Fix:** write pools at `out+64` always (host `audren.h`).
- **Detect elsewhere:** a pre-present hang with a high-rate IPC loop — identify the endpoint
  and command before guessing services. If audren Update is the loop, check OutStatus offsets
  against the game's SDK version; layouts differ between SDK generations. Silence (peak 0)
  plus no present is the signature.

## 2. Half the fps of a trivial game: TLS stubs vetoed all-or-nothing

- **Symptom:** ~15.5 fps in a 426×240 2D game, CPU-bound, governors already maxed
  (CPU 1.296 GHz, GPU 520 MHz), resolution changes do nothing.
- **Cause:** TLS read stubs never installed (`TLS_READ_STUBS sites=0`, offset fallback). One
  read kind (`virtual_tpidr`, offset 0x15ee8) overflows the LDR unsigned immediate, and the
  all-or-nothing installation vetoed the 122 hot TPIDRRO sites in the SDK (offset 0x18, in
  range). Every guest TLS read became a signal handler: 212,580 tls-read-traps / 60 frames =
  **3,543 SIGTRAP/frame** on the main thread (thread-cpu 38 ms/frame).
- **Fix:** install stubs per-kind; out-of-range sites (2) keep trapping, hot sites get stubs.
  Traps → 0, thread-cpu → ~20 ms/frame, frame 62 → 33.7 ms from this alone.
- **Detect elsewhere:** log line `TLS_READ_STUBS sites=0` or a trap counter in the thousands
  per frame. Any "fps too low for how light the game is" on this runtime: check traps first,
  before shaders, draws or clocks.

## 3. Hidden 720p raster: resolution env var is a no-op

- **Symptom:** present/swap expensive (10.5/8.4 ms) despite "640×360" configured.
- **Cause:** `XX_RENDER_W/H` is a no-op in this runtime; the game really rasterized 1280×720.
- **Fix:** `COTM_LOW_COMPOSITION=1 COTM_LOW_STORAGE=1` rasterizes 640×360 preserve (no
  stretch); qualification in `nvn_low_composition.h` adapted for the 640×480 panel (before,
  only 1280×720/640×360 qualified). Present 10.5 → 5.4 ms, swap 8.4 → 3.2 ms. Validate with a
  gameplay+HUD capture, letterbox intact.
- **Detect elsewhere:** measure actual raster size / present cost, don't trust the env var.
  (Inspired by Dani/Riosporteador124's render_scale pattern; his other techniques —
  per-game runtime, batching/culling, GPU floor only on R36Max — did not apply here.
  Licenses mixed/mostly none: read for ideas, copy nothing.)

## 4. Bindless texture handle lives in the fragment uniform buffer

- **Symptom:** draws unbound / black despite shaders compiling.
- **Cause:** the game never calls `BindTexture`; the texture handle is in the first 8 bytes of
  the fragment uniform buffer.
- **Fix:** host reads the handle from there when binding 14 has no known texture.
- **Detect elsewhere:** NVN game with zero BindTexture calls but textured draws — inspect
  fragment UBO head for handles.

## 5. Update RomFS must be BKTR-merged, not base RomFS + update ExeFS

- **Symptom:** hang on missing `Patch/MCR.bfsar`; after synthesizing `Patch/` from base, hang
  after frame ~66 on a text lookup (`HELP_DECIDE`).
- **Cause:** Switch updates are BKTR patches over the base RomFS; mixing update ExeFS with
  base RomFS is inconsistent.
- **Fix:** real BKTR merge (relocation 158 entries, subsection 101, AES-CTR per subsection
  with absolute counter): merged RomFS 36,324,268 bytes, 478 files (277 root + 201 `Patch/`).
- **Detect elsewhere:** any base+update title — merge first, debug second. A hang shortly
  after first frames on a resource/text lookup is a classic unmerged-update signature.

## 6. Graphics contract is per-SDK; zig cache can serve stale literals

- **Symptom:** wrong `InitializeGraphics`/`nvnBootstrapLoader` targets inherited from the
  previous port (Pipistrello); rebuilds that don't change behavior.
- **Cause:** contract offsets are SDK-version-specific (here 17.5.4:
  InitializeGraphics sdk+0x3fe940, nvnBootstrapLoader sdk+0x49a610); zig cache served a stale
  literal twice.
- **Fix:** derive contract from the game's own SDK; bust cache by changing a comment in the
  `.S` file when a literal edit seems ignored.
- **Detect elsewhere:** copied runtime from another port = re-derive every offset; "my change
  did nothing" = suspect build cache before logic.

## 7. Shader catalog details

- Variable `control_size` accepted (0x848–0x4000); compute heuristic `w70c==0xc` only with
  1 stage, otherwise draws stay unbound (black screen). Final catalog: 11 real GLES shaders
  (6 vertex + 5 fragment), zero new dumps from then on. GLSL source ships in the game via
  glslc — favorable vs opaque SASS.

## 8. Audio affinity and pointer fast path (launcher)

- `COTM_AUDIO_AFFINITY=1`: mixer on CPU2, callback CPU3, off the CPU0 game loop
  (mix costs ~210 ms/s). `COTM_POINTER_FAST=1` kept for the combined result.
- Final measured (launcher env, gameplay): **31.4 ms/frame (~31.9 fps)**, replay 17.9 ms,
  present 5.6 ms, RSS peak 294 MB, MemAvailable min 569 MB. `CC_TEX_HALF`/`XX_SKIP_MIPS`
  had no effect — bottleneck was CPU traps + raster, not RAM/textures.
