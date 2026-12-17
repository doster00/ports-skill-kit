# T2 (NVN→GLES): measure NVN pools by pagemap; a "stuck" load that was a save > 1 MiB

Origin: Graveyard Keeper Switch, RG43H, 2026-12-15 (`ports/graveyard-keeper/ESTADO.md`, "Phase 1c").

## Measure before blaming pools
- `tools/device/poolmem-nvn.py <pid> <log>` (copy of `ports/graveyard-keeper/experiments/switch-t2/console/poolmem.py`):
  reads the `NVN_MEMORY_POOL_BOUND` lines of the log and `/proc/<pid>/pagemap` (run with sudo; guest address = host address in T2)
  and gives RAM and swap by pool flags and by anonymous region. The process shows up as `terminator2d-ne`; find the PID by the exe.
- Sampler at fixed instants during the run: start it with `setsid nohup … </dev/null &` (with `ssh -n … &` it dies).
- GK: during the load, pools = 523 MiB of 2.37 GB of anon+swap; the rest is game heap. Cutting pools would not solve it alone.

## Texture upload in T2
- `CopyBufferToTexture` uploads to GL **straight from staging** (only the copied box). The texture's pool receives just a CPU
  mirror (CPU views, WriteTexels). A partial write does not re-read the pool. `GK_POOL_MIRROR_SKIP=1` (does not write the mirror, `stop`
  if someone needs it) + `GK_STAGING_DROP=1` (madvise of the consumed 0x14 staging) are in GK's runtime (`nvn_textures.h`,
  `nvn_replay.h`); gain only ~110 MiB there because pools 0x22/0xa2 are touched through another path.

## "Thrashing" that was not the blocker
- A load with 2.1 GB of anon on the RG43H (2 GB + 1.5 GB zram) has frames of up to 24 s, but finishes in ~400 s.
  What stopped the run was `STOP INVALID_SAVE_CREATE`: the world save (2.9 MB) exceeded the 1 MiB `SAVE_DATA_SIZE`
  in `save.h`. Raising it to 64 MiB → intro and world load. **When a stop happens near the end of the load, read the STOP in the log
  before attacking memory.**
