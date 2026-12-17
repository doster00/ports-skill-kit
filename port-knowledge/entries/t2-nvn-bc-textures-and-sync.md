# T2/NextOS loader (NVN → GLES): vanishing BC textures and synchronization slowness

Scope: NVN Switch games running on the T2 loader from the GPL3 source of 20XX/NextOS (the same one as Infernax),
on the R36S (RK3326, Mali-G31 r13p0, 1 GB). Measured on Torchlight II (`<ports>/torchlight2-nx`, probes e1-e17,
2026-12-07). Patches 33-38 of `scripts/patch_stage.py` and `src/tl2/tl2_bc_upload.h`, `src/tl2/tl2_ubo.h` of that port.

## 1. 3D scene without textures (only lit geometry)

Symptom: menu/stage drawn with the FixedFunction shader **without** `_T0`; `NVN_TEXTURE_REAL` only for RGBA8/targets;
the log has hundreds of `nvnTextureBuilderGetStorageSize` (e.g. 0x2c000, 0x56000) with no `nvnTextureInitialize` after them.

Cause: the game writes the real NVN `GetStorageSize`/`GetStorageAlignment` into the texture file and compares them
(Torchlight: `main+0x1996168`, `+0x1997544`, `cmp x0,[x23]; b.ne`). If they differ, it gives up on the texture with no visible error.
The BC block-linear layout of Zero/ZX (`zero_bc_layout.h`) is already Tegra's, but the total came out rounded to 4096;
in SDK 8.2 the block-linear aligns to **0x200** (512x512 BC1 with mips = 0x2b400, not 0x2c000).
Fix: BC total and BC alignment = 0x200 (patch 33). How to find the comparison point: map the NVN slot
(`build/dis/find_slot.sh <page> <offset>`) and read the code around the `blr` of GetStorageSize.

## 2. BC textures on the Mali-G31 blow the RAM

The R36S's Mali-G31 **has no S3TC/BPTC** (only ETC1/ETC2/ASTC). T2 decodes BC to full RGBA8: 15 menu 2048² BC3 atlases
= 240 MiB → `T2_MEMORY_FLOOR` on the first frame. Cheap solution (`tl2_bc_upload.h`, patch 34):
decode, halve (use the game's mips when they exist, otherwise 2x2 average) and upload in 16 bits
(opaque → RGB565, binary alpha → RGBA5551, continuous alpha → RGBA4444) = ~1/8 of RGBA8, smaller than the BC itself.
640x480 screen with a game made for 720p: no visible loss. `GL_TEXTURE_MAX_LEVEL` follows the uploaded levels.
Controls: `TL2_TEX_LOD` (1), `TL2_TEX_MIN` (128), `TL2_TEX_16` (1).

The `T2_MEMORY_FLOOR_MIB` floor only looks at `MemAvailable` and ignores what zram can still absorb: with zram active, 48 and 24
stopped at load; 12 passed (the peak is the load, afterwards ~110 MiB stay free).

## 3. Slowness: what weighed (Torchlight menu, 510 → 300 ms per frame)

| Measure | Gain | How to see it |
|---|---|---|
| Infernax production set (`COTM_GL_THREAD`, caches, `COTM_COUNTER_CPU_TIME=1`); **without** `COTM_ASYNC_FRAME` (it stops with `NVN_LC2_ASYNC_STAGE_PROGRAMS_UNQUALIFIED` outside Animal Well) | 66 ms of `glFinish` per counter disappear | `NVN_PROFILE_DETAIL counter-ms` |
| UBO: 4 MiB ring with `glMapBufferRange` UNSYNCHRONIZED + do not resend a block equal to the previous one (only 27% are sent) | replay 250 → 205 ms | `TL2_UBO_RING_PROFILE` |
| Private per-thread wait in ArbitrateLock and WaitProcessWideKey (T2 does `pthread_cond_broadcast(&kernel_changed)` at the end of **every** SVC and all of them slept on it) | 380 → 349 ms | strace: futex with EAGAIN; kernel perf |
| `SleepThread` directly in the signal handler (no `kernel_mutex` or broadcast) and no broadcast in 0x1a/0x1b/0x1c/0x1d | 349 → 318 ms | `perf -g`: caller `signal_dispatch` (svc 0xb) and `signal_handler` (lock) |
| Infernax's `port_clocks.py` (DDR 666, GPU 520, CPU performance, thermal guard) | 318 → 300 ms | the R36S reaches 82-83 °C in back-to-back probes |
| TLS stubs with a large offset (`virtual_tpidr` at TP+0x15ee0 does not fit the LDR immediate → T2 installed no stub: `TLS_READ_STUBS sites=0`) | 9.4 million fewer signals; little effect in the menu, counts in the load | `tls_trap_reads` in the `STOP` |

Stub for a large offset, same 16 bytes and no extra register:
`mrs rt,tpidr_el0; add rt,rt,#hi,lsl #12; ldr rt,[rt,#lo]; b return` (patch 35).

## 4. Profiling method on the R36S (perf and strace exist on dArkOS)

- The port's `scripts/perf_probe.sh <wait> <dur>` and `perf_g.sh` (with `-g`): run with `nohup` on the device in parallel with the
  probe (a local `ssh ... &` sometimes dies before writing). `sudo -n perf report --sort pid,dso` / `dso,sym`.
- Kernel 4.4 without `/proc/kallsyms`: `ffffff800899e7xx` at the top is the point after a context switch (sleep/wake);
  with `-g`, the first host-binary address in the chain (`addr2line` on WSL) shows who sleeps.
- `strace -f -c -p` for 10 s gives futex/nanosleep/rt_sigreturn (= SVCs per signal); `strace_tid.sh` separates by thread.
- `/proc/pid/task/*/stat` + `THREAD_ENTER ... host_tid` link the host tid to the game thread.

## Invisible text/UI with the T2 loader (torchlight2-nx, 2026-12-07)
- Symptom: art and logo appear, **no text** (not even "PRESS + TO PLAY"); the game seems not to accept buttons.
- Cause: **R8 font atlas with RRRR swizzle**; with `ZERO_ZX_GAME`, `nvn_texture_decode_upload` decodes R8 with identity
  (R,0,0,0 → alpha 0) because it expects Animal Well's `zero_r8_*` shader wrapper. A game with its own shaders = alpha always 0.
- One-probe diagnosis: `MOMO_TEXTURE_STATS=1 MOMO_TEXTURE_STATS_AFTER=<frame>` → `format=0x1 ... a=0..0/0`.
- Fix: apply the real swizzle on upload (patch 39 in `ports/torchlight2-nx/scripts/patch_stage.py`).
- Before concluding "button does not work", check `HID_SAMPLE` in the log and **read the screen**: TL2's title asks for **+**, not A.

## Battle Chasers on the RG43H Pro (2026-12-13)

- On ELF `018552f9`, the launcher with `BC_GL_CONTEXT bc_gles3=0` stopped before the first draw with `ZERO_R8_SHADER_WRAPPER`. With `BC_GLES3=1`, the same ELF on the same launcher created the first draw and presented frames. The GLES version reported by the driver (`OpenGL ES 3.2`) was the same in both cases. The runtime's `bc_gles3` value identifies the path used.
- KMS captures show whether the panel left the text console. Use dArkOS's FFmpeg to record raw `bgr0` and `tools/device/raw2png.py <file> 1024x768 bgrx` on the PC. The RG43H's FFmpeg has no PNG encoder. Probe with timeout and ES restoration in `<ports>/battlechasers/scripts/rg43h-probe.sh`.
- In this build, `T2_READBACK_OFF=2` mode still spent 78-115 ms per frame on readback before the first image. Mode `1` removed that cost from the sampled frames, but the panel stayed black. Use the KMS capture to confirm the image before comparing performance between modes.

## Mirrored/striped Unity PBR material: BC6H probe and R16 LUT (Pipistrello, RG43H, 2026-12-14)

Symptom: a 3D object with Unity's Standard (BRDF3, gamma space) looks like chrome: sharp reflection on a rough material and
white specular stripes. The translator was right (LOD = `r·(1.7−0.7r)·6`); the error was in two host textures.
1. **BC6H reflection probe** (NVN format 0x50, cube 1024², 11 levels) became **RGBA32F**. In GLES 3.0 float32 only
   filters with `GL_OES_texture_float_linear` (absent on the Mali-G52) and the host downgraded to `NEAREST` with no mip
   (`PIPI_FLOAT_LINEAR_NEAREST` in the log) → `textureLod` always at level 0. Fix: store as **RGB9_E5**
   (`glTexImage2D(face, lvl, GL_RGB9_E5, …, GL_RGB, GL_UNSIGNED_INT_5_9_9_9_REV)`), HDR and filterable in core ES3,
   4 B/px instead of 16 (a 1024² cube drops from ~134 MB to ~34 MB of GPU). RGBA16F also filters in core ES3 (8 B/px).
2. **R16_UNORM** (format 6, `NHxRoughness` LUT 256x64) was expanded to RGBA8 with the **low byte in R**: the sampled `.r`
   was noise, multiplied by 16 in the specular. Fix: R = `(v·255+32767)/65535`.
How to find it: force `pbrdbg` in Pipistrello's `gen_catalog.py` (horizontal bands with albedo; metallic/smoothness/LOD;
cube at the computed LOD; cube at LOD 0; alpha) and `grep -E "PIPI_FLOAT_LINEAR|R16_SAMPLING|ZERO_CUBE_REAL"` in the log.
Code: `ports/pipistrello/muse-handoff/pipistrello/build/native-pipi/{nvn_textures.h,nvn_render.h,nvn_texture_formats.h}`
(originals `*.before-e5`, `*.before-r16`). Applies to any T2 host with Unity PBR (Battle Chasers uses the same host).

### Continuation: the main cause was the VERTEX format table (Pipistrello, 2026-12-14)

The two fixes above were not enough: the console still had black/striped sides. Three measurements separated the parts:
1. **Texture**: ASTC 4x4 (NVN 0x79, 2048²) dumped with `PIPI_ASTC_DUMP=1` and decoded on the PC
   (`texture2ddecoder.decode_astc(data, w, h, 4, 4)`) came out intact → Tegra tiling and upload correct.
   Careful: the first upload comes zeroed (before the guest writes); skip dumps with only zeros.
2. **UV**: forcing `pbruv` in `gen_catalog.py` (left half = pure albedo, right = `fract(uv)` and blue if UV outside
   [0,1]) showed UVs outside the atlas and jumps between triangles.
3. **Cause**: `nvn_vertex_format.h` had entries added with the enum shifted: `0x11` (**RG16F**) read as
   RG8_SNORM, `0x29` (**RGBA16F**) as RGBA8_SNORM, and `0x0e/0x1a/0x1b/0x08/0x09` also wrong. A Unity mesh with
   vertex compression uses exactly RG16F (UV) and RGBA16F (normal/tangent). Official NVNformat enum: R8=1, R8SN, R8UI,
   R8I, R16F=5, R16=6, R16SN, R16UI, R16I, R32F=0xa, R32UI, R32I, RG8=0xd, RG8SN, RG8UI, RG8I, RG16F=0x11, RG16=0x12,
   RG16SN, RG16UI, RG16I, RG32F=0x16, RG32UI, RG32I, RGB8=0x19, RGB8SN, RGB8UI, RGB8I, RGB16F=0x1d, RGB16, RGB16SN,
   RGB16UI, RGB16I, RGB32F=0x22, RGB32UI, RGB32I, RGBA8=0x25, RGBA8SN, RGBA8UI, RGBA8I, RGBA16F=0x29, RGBA16,
   RGBA16SN, RGBA16UI, RGBA16I, RGBA32F=0x2e. Half in GLES3 = `GL_HALF_FLOAT` (0x140B), not normalized.
After the fix the 3D console matched the original texture (blue, gray buttons, logo) and a sprite that came out as a
blue silhouette (Pippit in the taxi scene) got its color back. NextOS's original table only has correct entries (the wrong ones
were ours); when adding a format, follow the enum above and log `PIPI_VERTEX_FORMAT_SEEN`.
Rule: **3D object with a "striped" texture → test UV before material**; a UV override costs one test.


## Graveyard Keeper (Unity 2018 IL2CPP) on the RG43H: replay, input, resolution and memory (2026-12-15)

Folder: `<ports>/graveyard-keeper/experiments/switch-t2` (ESTADO.md "Phase 1b"). Applies to other games on the T2 loader.
- **Before optimizing, turn diagnostics off**: the inherited `run-test.sh` turns on `BC_DIAG=1 BC_SHADER_DUMP=1`.
- **Linear searches in the replay**: `nvn_render_resources` scans 4096 textures on every draw without `COTM_RESOURCE_LOOKUP_CACHE=1`
  (and the 256-entry hint table collides: raise it to 4096); `nvn_program_resolve_key2`/`nvn_program_find` scan 1024
  programs: revalidated hash hint. GK: CPU replay 49 → 22 ms/frame, period ~100 → ~70 ms.
- **Per-thread profile**: `perf record -p <pid>` + `perf report --sort pid` and `--tid`; the right pid = the exe's (`readlink
  /proc/<pid>/exe`), not the wrapper (GK's `console/perfgk.sh`). Sum the cores: if no thread saturates, the time
  is in serial waits (glFinish, inter-thread sync), not in CPU.
- **Async queue + `COTM_EARLY_FENCE=1`** solves Unity 2018's "command ring reuse before completion"
  (the game's fence is signaled at the end of the CPU replay), but the GPU time only migrates from glFinish to the swap.
- **Button injection**: `inject.py` "a" = BTN_SOUTH = Switch **B** (HID 0x2). "Press any button" screens
  accept it, menus do not (B = back). Use "b" (BTN_EAST) for the game's A. Check `HID_SAMPLE buttons=`.
- **Black screen with only a text box** may be the "Press A" screen (opaque full-screen black quad): press A before
  hunting for an empty draw. Per-draw census: `MOMO_FBO_FRAME=N MOMO_FBO_FRAMES=1` (nonblack per draw) + `MOMO_ATTR_PAIR=v/f`
  + `MOMO_TEXTURE_STATS=1` (content/swizzle of the sampled texture).
- **Dock mode with reduced resolution does not suit a game with a minimum integer zoom**: at 640x360/960x540 the UI is cut off
  (only 720 height frames it) and the cost barely changes when the bottleneck is CPU. Measure first: period 88/88/93 ms.
  1920x1080 constants to change, if needed: Unity render, NVN window (backbuffer), backbuffer depth (via the
  `nvnTextureBuilderSetSize2D` shim) and the C# defaults (GK's `pipi_dock_res.h`).
- **Memory**: `BC_MEMORY_BUDGET_MIB` (default 1536) is the total the guest sees; below what is needed the game's malloc
  aborts (AbortObserver + SIGILL). Above the RAM, the kernel's zram absorbs until it stalls in thrashing. Measure with smaps
  (anon/swap) + `/sys/kernel/debug/mali0/gpu_memory` (GPU pages): GK's `console/memgk.sh`.
