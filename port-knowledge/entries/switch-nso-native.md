# Switch game running natively (ARM64 NSO) on an ARM Linux console

A Switch game's code is already AArch64. Instead of emulating, you load `main`/`sdk` (NSO) into the process, replace
Horizon with a host (`fs`, `hid`, `audren`, `vi`, `nvdrv`… services) and translate the NVN graphics API. On our consoles
this is the only plausible Switch route: emulators (yuzu/Ryujinx/Citron) do not fit in 4x A53 with 2 GB.

- **Sources of game data:** games, keys and firmware come only from the user's own console and cartridges, dumped by the
  user. The project never downloads, ships or looks for keys, NSPs/NSZs or firmware elsewhere.
- Scope observed: analysis of 2026-12-01 for Animal Well (RG43H Pro, RK3562, Mali-G52, 2 GB, dArkOS 1.13, kernel with
  39-bit VA). Updated 2026-12-03: the route already runs games (table below).

## Where we are (2026-12-03)

| Game (engine, graphics API) | Result | Project |
|---|---|---|
| Aggelos (Clickteam, NVIDIA OpenGL) | **playable on the RG43H, confirmed by the user**; 30 fps (game pace), RSS 330-430 MB; R36S ~14-20 fps in the forest | `aggelos` |
| Crypt Custodian (GameMaker 2024.4 YYC, NVIDIA OpenGL) | **playable on the RG43H** (~56 fps) **and on the R36S** with `CC_DRAWSKIP=1` (~47 steps/s), approved | `crypt-custodian` |
| Gunbrella (GameMaker YYC, NVIDIA OpenGL) | R36S: intro playable by capture on day 1 (CC runtime + applet v8); GPU/heat ~21 fps; see [GPU per draw](gpu-per-draw-game-shaders.md) | `gunbrella` |
| UnMetal 1.2.0 (own Unepic engine `bwin`, NVIDIA OpenGL, no `subsdk1`) | Gunbrella runtime built with no code change (only `ORDER` without `subsdk1` in `prepare.py`); not tested on a device (2026-12-07) | `unmetal` |
| Torchlight II (Runic/Ogre, NVN, 64 loose GLSLC shaders) | R36S: title/menus/creation at 6-8 steps/s at 640x360 with malisx2; the level does not load (OOM, heap >1.3 GB); x18/glibc, 1 GB read and libmali hang in [droidplay-linux-pitfalls](droidplay-linux-pitfalls.md) | `torchlight2` |
| Animal Well (own engine, NVN) | image on the RG43H ~20 fps; R36S ~9 steps/s; route closed (a PortMaster port already exists) | `animal-well` |
| 20XX (NVIDIA OpenGL, third party) | source reading only | [portlandia](switch-native-recomp-portlandia.md) |

**First of all, look at the RomFS:** if it is just a `project.pck` (magic `GDPC`), the game is Godot and runs on PortMaster's Godot runtime, with no NSO/NVN
(Primal Planet, 2026-12-09: [godot4-pck-switch-no-mali](godot4-pck-switch-on-mali.md)).

**One-line triage:** `subsdk*` with `opengl` + `eglGetProcAddress` → reuse the NextOS runtime (days; see
[switch-opengl-runtime-nextos](switch-opengl-runtime-nextos.md)). NVN → per-game shader catalog (weeks, slow pace on Mali).

### FNA3D with EGL imports and an NVN renderer

In Absolum v655360, the executable imports EGL, but the NVN function names, the reference to the FNA3D_Driver_NVN.cpp driver and shaders.nx.bin identify the active renderer. The SDL3 layer explains the presence of EGL. NextOS with EGL hooks reached the SDK, while DroidPlay Linux/Vulkan with the Absolum profile and 182 translated GLSLC shaders opened the title on the RG43H Pro. When the version changes, identify the subsdk again by content: Absolum's video module changed slot. See <ports>/absolum/STATUS.md.

### Unity with NVN shaders in AssetBundles

In Unity builds before 2019.3, the Switch subprogram may carry one NVN stage per blob, with a 0x10-byte header. The Unity reader in DroidPlay's `shader_split.py` opens UnityFS, decompresses the subprograms and identifies the stage by `m_ParsedForm`. `map.tsv` gives the bundle, the serialized member, the shader name and the variant. In Graveyard Keeper 2018.3.6f1, this path allowed selecting a fragment by hash, translating it with `spv_build.py` and validating the output with `spirv-val --target-env vulkan1.1`. Evidence in `<ports>/graveyard-keeper/ESTADO.md`.

## Known families


| Family | What it brings | State for us |
|---|---|---|
| Third-party loader inside an APK (Well Dweller) | `lib*_loader.so` with `nn::*` implemented and GLES3; we load the `.so` with gmloader-next | ran ~60 fps on the RG52 (2026-11-08), screen not confirmed: [wdloader archive](../../archives/welldweller-wdloader/ARQUIVO.md) |
| Packaged per-game runtime (NextOS CotM v1.0.7) | game-specific NVN → GLES2 | installation validated by NextOS on dArkOS; not generic |
| Per-game NextOS loader (PORTLANDIA adapter: 20XX, T2, Animal Well) | AArch64 ELF that maps the original NSOs and handles `svc`/TLS via `brk`; NVIDIA EGL/GL or NVN → GLES2; GPL3 sources in the package | sources read 2026-12-02, did not run on our side; author: `testing`; see [switch-native-recomp-portlandia](switch-native-recomp-portlandia.md) |
| [nxnative](https://github.com/seedds/nxnative) (MIT) and [DroidPlay Core](https://github.com/enjoyerofslop/droidplay-core) (MIT, Android) | NSO rewriter + host replacing Horizon + NVN → Metal (Mac/iPhone) or → Vulkan (Android); per-game profiles in `dm/games/<titleid>/` | **no Linux ARM64 host**; the Android/Vulkan host is the starting point; it must be ported to KMS/DRM + libmali Vulkan |

- **GameMaker YYC on Switch** (Crypt Custodian 1.0.3, 2026-12-02): `main` is the whole YYC runner, already AArch64 (`gml_*` code + runner
  of the same version), and `subsdk0` is `opengl` with EGL + GLES via `eglGetProcAddress`; `game.win` shaders in GLSL ES. It is the same family as
  Aggelos (Clickteam) and much shorter than translating the PC x86-64 YYC. Applies to other GameMaker YYC games without an Android/Linux build (Berserk Boy,
  Death's Gambit): look for the Switch version before thinking about recompilation.
- NSZ (compressed NCZ) → exact NSP without keys: [`tools/switch/nsz2nsp.py`](../../tools/switch/nsz2nsp.py); check with `swpkg.py nsp --hash`.
- Input and limit: the NCAs are encrypted. Only the user's own dumped game files are used, and only with keys dumped from the user's own console (see [protection and licensing](protection-and-licensing.md)).
  The user brings ExeFS/RomFS extracted from their own console; the project checks them with
  [`tools/switch/swpkg.py`](../../tools/switch/README.md) (`nsp` without keys; `exefs`/`nso` on the extracted files).
- The test that decides the version: build-id of `main` (`swpkg.py nso`) equal to the profile/runtime one. A different version = the profile's addresses,
  patches and shaders do not apply.
- Memory budget: image = text+ro+data+**bss** of all modules (`.bss` can be huge: Animal Well ~537 MB
  according to the nxnative profile) + game heap + textures. Virtual reservation (3.5 GB in the Animal Well profile) is not RAM;
  with 39-bit VA it fits, but measure RSS on the device. BC: the Mali-G52 has none; DroidPlay decompresses on the CPU, which
  increases RAM (they report 4.3 GB against 2.4 on the Mac in Mario Kart 8 on a Mali-G715).
- Work order (one phase at a time): ExeFS checked → map NSOs and relocate → rewrite (SVC, `tpidrro_el0`) →
  `nnMain` reaches the services → `vi`/window → NVN: device, shaders (BNSH → SPIR-V) and first frame on
  VK_KHR_display ([a single instance](vulkan-display-single-instance.md), [WSI on dArkOS](vulkan-wsi-dsi.md)) → audio → input → saves.
- Limits: Switch shaders go through Ryujinx.Graphics.Shader at build time (.NET on the PC/WSL, not on the console). Vulkan features
  required by the Android host (descriptor indexing, formats) not yet audited against the Mali-G52
  ([descriptor indexing](vulkan-descriptor-indexing.md)).
- **Host made for bionic running on glibc** (DroidPlay → Linux, RG43H 2026-12-01): glibc's `pthread_exit` unwinds the stack via DWARF
  (`_Unwind_ForcedUnwind`) and lands in guest/gate frames → SIGSEGV in `libgcc_s` when a game thread exits. Fix: `setjmp` in the host
  thread function and `longjmp` on exit, returning normally (`animal-well/src/dmlinux/apply-patches.py`). Build with `-D__ANDROID__` (x18 path),
  `-march=armv8-a` (A53 has no LSE), trixie's gcc 14 runtime. x18 survived glibc in the self-test and in 90 s of play.
- Measured: Animal Well 1.0.10 on the RG43H with a null NVN backend = 60 fps of logic, RSS 602 MB (the 536 MB bss almost all untouched).
- Image (RG43H 2026-12-01): own front end with VK_KHR_display on the replay's single instance (`animal-well/src/dmlinux/front_linux.c`); the game's shaders
  translated on the PC (shader_split + spv_build, .NET 10); `DM_VK_POOL=0` mandatory on Mali ([nullDescriptor + textureSize](mali-nulldescriptor-texturesize.md)).
- **Unity 2020.3 (Switch) → SPIR-V already works with no adjustment** (Infernax 12-05 and Chained Echoes 12-06, 2020.3.36f1): 3,551 and 3,870 shaders, 0 failures.
  Ready-to-copy script (change `port`, `DM_GAME`): `<ports>/chained-echoes/scripts/wsl/shaders-ce.sh` (split → `build/nvn/pkg`,
  spv → `build/nvn/spv`; ~10 min on a 4-CPU WSL). The profile needs `shader_groups	/Data/=data`. On exFAT the spv folder takes ~1.7x (129 → 223 MB).
  Copy with `tar | ssh tar -x` (a single stream), not scp of 9 thousand files.
  Animal Well: opening on screen at ~20 fps (logic alone ran at 60).
- Sound (DroidPlay → ALSA): `DM_AUDIO=1`, and call the host render in whole 5 ms quanta (240 frames at 48 kHz); a larger request comes back with the remainder in
  zeros without consuming the queue and the whole game runs slower (clock 0.861 with dArkOS's plug period of 1114). `animal-well/src/dmlinux/coreaudio_alsa.c`.
- Source: `<ports>/animal-well/STATUS.md` and `experiments/2026-12-01-switch-nsp.md`.

- Inverted scenery with a readable HUD (Absolum, RG43H 2026-12-04): use the per-pass profile to find the first draw that samples the already rendered scene and composes it before the HUD. Test the V reflection only in that draw's shader, with temporary shader and save directories. Compare a KMS capture of the stage before/after. In Absolum, this fixed scenery and characters in the first stage with the HUD preserved. Evidence and shader version in `<ports>/absolum/STATUS.md`.

## audren REV11, recording state and GL capture on the R36S (UnMetal, 2026-12-07)
- `AUDREN_REVISION_UNSUPPORTED detail=0x3b564552` = REV11 ("REV;"). Treat as REV12 (same layouts; REV12 only adds
  compressor statistics and splitter reset). Ready patch: `<ports>/unmetal/src/tools/build.py` ("audren REV11" block).
- `UNIMPLEMENTED_IPC_COMMAND 0x43` in EP_APP_FUNCTIONS = `SetGamePlayRecordingState`: answer ok.
- Capture on the R36S (kmsgrab does not work): `CC_GLSHOT=1` **and** `AGG_ENV=XX_CAPTURE=1`; the original `xx_capture_frame` silently drops
  the frame if the game left a GL error in the queue: drain `glGetError` before `glReadPixels` (same build.py).

## DroidPlay Vulkan: inverted image and broken render passes (Absolum, 2026-12-08)

- DroidPlay's Vulkan backend (f9c4792d) ignores `nvnCommandBufferSetViewportSwizzles`; FNA3D games (bottom-left origin + NEGATIVE_Y) come out partly upside down. Fix: apply NEGATIVE_Y as an inverted viewport in `draw_dyn_state` (patch in `<ports>/absolum/build/w/patch-vpswz.py`). Do not change shaders or the front end's presentation to compensate.
- To see the bottleneck: `prof_now`/`dump_now` alongside `DM_DUMP_DIR`. A high "N passes continued after a cut", with 1-draw pieces at ≥0.5 ms, indicates pass restarts (load/store on the Mali tiler). To find the op that cuts, log `h.op` before `rp_end()` in the `mtl_exec` loop (patch in `build/w/patch-keep.py`). In Absolum the cut comes from `OP_BARRIER`, one barrier per SpriteBatch batch.
- **Deferred barrier** (`<ports>/absolum/build/w/patch-bardefer.py`, applies to `gfx_vk.c` + `gfx_vk_draw.inc`): `OP_BARRIER` with an active pass only marks it pending; in `vk_draw_`, after `stage_textures` and before `rp_prepare_`, the pass is ended only if a texture/image of the draw is a target of it (same `vtex` or same `store`; an unresolved texture counts as a hit). `DM_VK_BAR_DEFER=0` restores the old behavior. Absolum RG43H 640x360: scene from 39 pieces/43 ms to 5 pieces/24.5 ms, frame GPU 54→29 ms, 14-17→25-33 FPS, image intact. Applies to any FNA/XNA (SpriteBatch) game on the Vulkan replay.
- The 5 remaining pieces are the block submission every 64 draws (`DM_VK_MID_DRAWS`). **Do not raise it to 512 on Mali**: ~1 s of GPU per submission, game at 1 FPS.
- malisx2 0.5.1 from dArkOS 1.13 (`DARKOS_VULKAN=malisx2`) in the same test: ~76 µs per draw against ~80 µs for libmali, 1-draw pass more expensive (1.4 against 1.0 ms) → no gain for this kind of game.
- Separating fixed per-draw cost from per-pixel cost: measure the same scene at 2-3 resolutions (`DM_DISPLAY_W/H`) and fit `a + b·pixels` per draw. Absolum/G52: ~28 µs fixed per draw (Mali JM job), so ~300 draws cost ~8 ms at any resolution. `perfoc` changed ~3%. Irregular slowness with 200-300 ms submissions = swap (see `pswpin`), not GPU. Script: `<ports>/absolum/build/w/bench.sh`.

## Extracting NSZ base + update (BKTR) without a ready `gk_out` (2026-12-14, Graveyard Keeper)
- `nsz -D` (pip `nsz` in a venv) → NSP; `hactool -t pfs0 --outdir` → NCAs. hactool 1.4 aborts on a 17-byte key from a fresh
  keys file (dumped from the user's own console): filter to only 32/64/512-hex values (`<ports>/graveyard-keeper/experiments/switch-t2/keys-hactool.py`).
- Update ExeFS: `--titlekey=<tik+0x180> --basefake --exefsdir=…` on the update's program NCA.
- Merged RomFS: `--basenca=<base NCA> --romfsdir=<folder>` on the update NCA. **`--romfs=file` writes nothing in
  "Patch RomFS"** (prints "Done!" with no file), and `--baseromfs` with the final level fails ("directory cache"). The two title keys
  go in a `title.keys` (`rights_id(tik+0x2a0) = titlekey`) inside a temporary HOME (`03-romfs-merge.py` in the same folder).
  Then `mkromfs.py` (Battle Chasers tree) generates the image that the NextOS runtime hands to `MountRom`.
- Do not print hactool's full output: it shows the decrypted title key and the warnings list key values.

## T2 loader (NVN→GLES) on a Unity 2018/SDK 7: barriers and translator (2026-12-14, Graveyard Keeper)

Code in `<ports>/graveyard-keeper/experiments/switch-t2/build/` (`native-gk` runtime = `native-pipi` + swaps with `.before-*`).
- **Services that Pipistrello did not use:** `csrng` 0 (getrandom), `aoc:u` 3 (0 DLC), `pl:u` (shm 0x1100000; free source at offset 8,
  `pl_gk.h`), **PlayerSelect 0x10** applet (`applet_gk.h`: PopOutData = UiReturnArg 0x18 with the lab uid), IProfile 10/11
  (profile photo: a hand-assembled 141 B baseline 8x8 JPEG is enough).
- **SDK 7 NVN window builder**: +0x10 count, +0x18 textures, +0x28 interval-1 (read from the sdk setters). Shader control 0x850.
- `T2_GPU_PIPELINE=0` when `NVN_COMMAND_REUSE_BEFORE_COMPLETION` shows up.
- **Dock resolution in Unity Switch**: there are two functions. The `SetResolution` one (reads cmd 60) does not decide the targets; the render
  one does (1280x720, dock/boost → 1920x1080 with `ORR #0x780` + `MOVZ #0x438`). Find both with MOVZ 1920/1080 (`find-dock-movz.py`)
  and patch both; even so the UI may stay at 1920x1080 ("giant" image): a third one is still to be found.
- **Maxwell translator** (`translator.py`): TEXS as integer (per yuzu; sampler = 128+32*slot); IMNMX; FSET imm; full XMAD;
  **LDC: bank in bits 40:36 and signed offset in bits 35:20** (the common `cbuf()` reads 38:34 and gets the bank wrong); **BRX** = compiler
  switch: `LDC Rx, c1[Ry]` + `BRX Rx - k`, offset table in the embedded cb1 (last 256 B of the code); target = next
  instruction + offset + value, relative to the program start (after the SPH). A depth-1 3D texture can be sampled as 2D.
- Validation: `glslangValidator` on WSL over every `out/*.vert|frag` (`val.sh`) before compiling the catalog.
