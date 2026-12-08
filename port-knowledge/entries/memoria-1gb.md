# Fazer caber em 1 GB (RG43V, R36S)

- Escopo: RG43V (963 MB), R36S (~895 MB), dArkOS com zram; Hades, Swords of Ditto, Graveyard Keeper, Moonlighter, nov/2026.
- Meça primeiro: RSS + swap no pico (`handheld.py collect`, log `[fps] rss`). ES aberto usa ~230 MB; sobra ~630 MB.
- O que funcionou:
  - Recomprimir texturas ASTC para blocos maiores (Hades 5x5/6x6 → 8x8: 986 → 502 MB) ou metade do lado com cabeçalho original (`texhalf`).
  - Áudio grande e incompressível (FMOD, 97 MB) como `MAP_SHARED` de arquivo (`filemap` do hdloader): sai do RSS.
  - Limitar blocos de alocação Vulkan (`vkblock=32`: GPU 321 → 265 MB).
  - pmunity: passo `textures` ASTC (Graveyard Keeper 1027 → 272 MB).
- O que não funcionou / é perigoso:
  - (06/12, Chained Echoes) **Meça a RAM real da zram antes de concluir "não cabe"**: `VmSwap` mostra o volume lógico, não o físico.
    Leia `/sys/block/zram0/mm_stat` (colunas: orig, compr, mem_used, limit, **max_used**) a cada 5 s junto com o RSS; RAM física ≈ RSS + mem_used.
    Unity Switch comprimiu 3,45:1 (1255 MB → 377 MB). Pronto em `<ports>/chained-echoes/scripts/r36s-boot.sh` (campo `zram_mb=`).
  - Shaders/pipelines Vulkan aumentam a pegada: o mesmo jogo que sobrevivia sem shaders foi morto por OOM aos 90 s com eles. Meça de novo após cada fase.
  - (06/12, Olija) Kernel 4.4 do R36S: zram só com `lzo`/`deflate`; pedir `lz4` falha calado. Antes de comprimir texturas,
    faça censo por dono (`UA_GC_CENSUS` + `gccensus.req`, `UA_DUMP_TEXTURES`, `UA_MEM_LEDGER`): no Olija o grosso era heap do
    Mono (finalizadores vazios, pools pré-alocados, `List(32)`) e malloc do driver por RenderTexture, não pixels
    ([mali-rendertexture-malloc.md](mali-rendertexture-malloc.md)). Lance pelo launcher que fecha o ES ([launcher-fecha-es.md](launcher-fecha-es.md)).
  - Zram temporária: prefira **zram extra por sessão** (`zram-control/hot_add`) a resetar a zram0 do firmware; ver [Adaptadores NextOS](adaptadores-nextos-licoes.md).
  - zram com PNG/WAV/ASTC rende pouco.
  - **Swap em arquivo de loop no exFAT travou o R36S** (só desligando no botão). Não repita.
  - Jogo que mantém o mundo carregado (Graveyard Keeper ~1,4 GB) ou GameMaker com WAD enorme (Ditto) não cabe.
- Fonte: `<ports>/hades-texreduce`, `hades-port`, `sword of ditto/dev`, `graveyard-keeper/ESTADO.md`.
