# DroidPlay (Switch NVN → Vulkan) on Linux ARM: x18, giant reads, G31 libmali, resolution, navigation

- **Scope:** Torchlight II 1.0.5 (Switch, NVN) on the R36S (RK3326, Mali-G31, dArkOS, 895 MB), DroidPlay `f9c4792d` with the Animal Well Linux
  patches, 2026-12-07. Project: `<ports>/torchlight2` (STATUS.md). Applies to any NVN game through DroidPlay on Linux
  (Chained Echoes, Absolum, Animal Well).

## x18 corrupted by glibc/libmali → SIGSEGV in `nn::os::GetTlsValue` (+0x1f8)

- **Symptom:** crash in `sdk+…` right after the rewritten `mrs tpidrro_el0`, `addr=0x1f8`, `x8=0`; `x18` points near the host's `sp` (e.g. sp−0x1740,
  always the same offset). Appears after NVN calls that do Vulkan work (first arena).
- **Cause:** the host uses x18 as the pointer to the slot block (Android path). On Android the ABI reserves x18; on Linux, glibc and libmali/malisx2
  are not built with `-ffixed-x18` and may use it as a temporary. The host is built with `-ffixed-x18`, but the libraries it calls are not.
- **Fix:** save x18 at the `dm_bigstack_enter` entry (frame 0xa0 → 0xb0, x18 at +0xa0), reload it after `dm_bigstack_top` and after the
  implementation, on both paths; the no-stack-switch path (main thread, which runs on the host stack) is no longer a tail call.
  Ready-made script: `<ports>/torchlight2/src/dmpatch/tl-patches.py` (block 2, idempotent). In a custom HLE that calls `LOG`/glibc and returns to the game,
  call `dm_slots_thread_init()` before returning.
- NVN command-recording functions (`nvnCommandBuffer*`) do not go through the bigstack; if the symptom returns, look there.

## Game reads a whole 1 GB file into the heap → OOM at 1 GB

- Symptom: RSS climbs ~65 MB/s (card speed) with nothing in `DM_FSLOG` (the line only appears at the end of `ReadFile`); with a smaller pool, the game reports
  `Failed to allocate <file size>`.
- Fix: `DM_READ_MMAP_MB=<n>` (same script, `hle_fs.c` block): a read ≥ n MB becomes `mmap(MAP_PRIVATE|MAP_FIXED)` of the file over the game's
  buffer (clean pages, discardable by the kernel), `pread` only at the ends. Requires the buffer and offset to have the same remainder mod 4096 (Torchlight: 0/0).
  DroidPlay equivalent of Crypt Custodian's `CC_ROMFS_MMAP`.

## The R36S's libmali r13 hangs the GPU with translated shaders → use malisx2

- Torchlight: first full-screen quad with the translated `FIXEDFUNCTIONPS_T0` PS → a submit of 8–26 s and `VK_ERROR_DEVICE_LOST`. Ruled out one by one:
  VS loop, unused GroupNonUniform capabilities, out-of-range cbuf index, texture sampling. With **malisx2 0.6.1** (`VK_ICD_FILENAMES=~/malisx2pkg/icd.json`)
  it runs without hanging (and gains timestamps → `prof_now` works). Quick bisection test: replace the suspect `.spv` in `DM_SPV_DIR` with a fixed-colour PS
  (glslangValidator) and see whether the hang goes away.

## Game that picks 1080p/720p by operation mode

- If `main` does not import `oe::GetDefaultDisplayResolution`, it uses `GetOperationMode` and constants: look for MOVZ `#0x500/#0x2d0` near `#0x780/#0x438`
  (search script in Torchlight's STATUS) and replace them with cuts recorded in the provisional profile's `patches.py` (`CUTS = {build_id: [(off, orig, new, reason)]}`,
  original bytes checked by `patch_nso`). Ready-made generator: `<ports>/torchlight2/scripts/gen-res-patches.py`. Use with `DM_OPMODE=0`.
  Torchlight: 640x360 kept the interface correct and doubled the fps of 720p.
- **Switch Unity (Minishoot 1.0.6, 2026-12-09):** the down-res only takes effect in **dock mode**. The resolution function does `GetOperationMode==1 → mov #0x780/#0x438`
  (two branches, 4 MOVZ); `DM_DISPLAY_W/H` has no effect because there is no import. Change only the dock constants and run with `DM_OPMODE=1`.
  Generator: `<ports>/minishootadventure/scripts/gen-res-patches.py`. 960x540 on the RG43H: title from 25 → 60 fps, correct interface.

## `patch_nso`: jump table with the base copied

- `assert tgt, 'jump table …'` on `adrp x18; add x18; mov xC,x18; ldrsw x18,[x18,xI,lsl #2]; add x18,x18,xC; br x18` with `cmp wI,#N … b.hi` a few stores earlier:
  `jump_base_copied` detector in the same script (block 1), tried only after all the others.

## Navigating game menus over SSH

- A timed script (`DM_KEYS`) goes out of step because loading varies by 20–30 s between runs. Use `DM_CTL=<file>` and append lines `A~0.3`, `Down~0.3`,
  `shot <png>`; look at the capture and decide the next step. Helper: `<ports>/torchlight2/scripts/r36s-tlk.sh <name> <wait> <keys…>`.
  Disabled menu items are not skipped; after `B` the cursor returns to the top.
- Per-pass profile (only with a driver that has timestamps, e.g. malisx2): `DM_CTL=<file>` and create `prof_now` in the same folder.

## Measured limit on the R36S

- Torchlight II: the game's anonymous heap ~560 MB in the menu and >1.3 GB when loading the level; OOM even with 1.5 GB of extra zram (ratio ~2.6:1). A Switch game
  built for 3+ GB needs memory cuts in the game itself (or a 2 GB console) before any fps optimization.

## Mali-G31 (Vulkan 1.0): SIGSEGV in libmali with pixel shaders that use subgroups

- Symptom (Minishoot Switch, Unity 2022.3, R36S, 2026-12-09): `CRASH sig=11 ... libmali.so+0x83cd3c` on the "NVN queue repla" thread when building a pipeline,
  right after `[RED] ... SPIR-V module 0x10300 with subgroup instructions: goes to the 1.0 driver as is`. The startup log shows
  `subgroup operations in stages 0x7fffffff (0 of them)`.
- Cause: Vulkan 1.0 has no `VkPhysicalDeviceSubgroupProperties`; the host is left with `g_sg_stages = ALL` and does not trigger `spv_limits`,
  which already knows how to rewrite (pixel shader: lanes of the 2x2 quad via `FragCoord` and `OpGroupNonUniformShuffle` via fine derivatives; other stages: one lane).
  Unity 2022 uses SHFL+FSWZADD (derivatives) in URP Particles/Unlit, TMP SDF, UI: 68 of 4,858 modules in Minishoot. Infernax/CE (2020.3) did not.
- Fix: `DM_VK_SG_STAGES=<mask>` (0 on the G31) via the idempotent patch `<ports>/minishootadventure/src/dmpatch/ms-patches.py`
  (applied by the port's `build-nvn.sh`; without the variable the host behaves the same). Check in the log: `the GPU runs subgroup operations in stages 0 only`.
- Finding the modules: `spirv-dis X.spv | grep OpGroupNonUniform` (the declared capability alone does not count) and cross the hash with `build/nvn/map.tsv`.
- Minishoot also hits the R36S memory wall (Unity heap >1.6 GB from global objects alone, before the title; zram deflate 4.6:1 is not enough).
  `SMAPS=` in `<ports>/minishootadventure/scripts/r36s-boot.sh` + `smaps.awk` separate anonymous heap from GPU/files at chosen seconds.
