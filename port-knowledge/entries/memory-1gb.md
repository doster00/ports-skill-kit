# Making it fit in 1 GB (RG43V, R36S)

- Scope: RG43V (963 MB), R36S (~895 MB), dArkOS with zram; Hades, Swords of Ditto, Graveyard Keeper, Moonlighter, Nov 2026.
- Measure first: RSS + swap at peak (`handheld.py collect`, log `[fps] rss`). ES open uses ~230 MB; ~630 MB is left.
- What worked:
  - Recompress ASTC textures to larger blocks (Hades 5x5/6x6 → 8x8: 986 → 502 MB) or half the side keeping the original header (`texhalf`).
  - Large incompressible audio (FMOD, 97 MB) as a file `MAP_SHARED` (`filemap` in hdloader): it leaves the RSS.
  - Limit Vulkan allocation blocks (`vkblock=32`: GPU 321 → 265 MB).
  - pmunity: ASTC `textures` step (Graveyard Keeper 1027 → 272 MB).
- What did not work / is dangerous:
  - (2026-12-06, Chained Echoes) **Measure the real zram RAM before concluding "it does not fit"**: `VmSwap` shows the logical volume, not the physical one.
    Read `/sys/block/zram0/mm_stat` (columns: orig, compr, mem_used, limit, **max_used**) every 5 s together with RSS; physical RAM ≈ RSS + mem_used.
    Unity Switch compressed 3.45:1 (1255 MB → 377 MB). Ready in `<ports>/chained-echoes/scripts/r36s-boot.sh` (field `zram_mb=`).
  - Vulkan shaders/pipelines increase the footprint: the same game that survived without shaders was killed by OOM at 90 s with them. Measure again after each phase.
  - (2026-12-06, Olija) R36S kernel 4.4: zram only with `lzo`/`deflate`; asking for `lz4` fails silently. Before compressing textures,
    take a census by owner (`UA_GC_CENSUS` + `gccensus.req`, `UA_DUMP_TEXTURES`, `UA_MEM_LEDGER`): in Olija most of it was Mono
    heap (empty finalizers, preallocated pools, `List(32)`) and driver malloc per RenderTexture, not pixels
    ([mali-rendertexture-malloc.md](mali-rendertexture-malloc.md)). Launch through the launcher that closes ES ([launcher-closes-es.md](launcher-closes-es.md)).
  - Temporary zram: prefer an **extra zram per session** (`zram-control/hot_add`) over resetting the firmware's zram0; see [NextOS adapters](nextos-adapters-lessons.md).
  - zram with PNG/WAV/ASTC yields little.
  - **Swap on a loop file on exFAT froze the R36S** (only a button power-off recovered it). Do not repeat.
  - A game that keeps the world loaded (Graveyard Keeper ~1.4 GB) or GameMaker with a huge WAD (Ditto) does not fit.
- Source: `<ports>/hades-texreduce`, `hades-port`, `sword of ditto/dev`, `graveyard-keeper/ESTADO.md`.
