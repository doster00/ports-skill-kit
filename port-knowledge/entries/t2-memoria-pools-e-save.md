# T2 (NVN→GLES): medir pools NVN por pagemap; carga "travada" que era save > 1 MiB

Origem: Graveyard Keeper Switch, RG43H, 15/12/2026 (`ports/graveyard-keeper/ESTADO.md`, "Fase 1c").

## Medir antes de culpar pools
- `tools/device/poolmem-nvn.py <pid> <log>` (cópia de `ports/graveyard-keeper/experiments/switch-t2/console/poolmem.py`):
  lê as linhas `NVN_MEMORY_POOL_BOUND` do log e o `/proc/<pid>/pagemap` (rodar com sudo; endereço guest = host no T2)
  e dá RAM e swap por flags de pool e por região anônima. O processo aparece como `terminator2d-ne`; ache o PID pelo exe.
- Amostrador em instantes fixos durante a rodada: iniciar com `setsid nohup … </dev/null &` (com `ssh -n … &` ele morre).
- GK: na carga, pools = 523 MiB de 2,37 GB de anon+swap; o resto é heap do jogo. Cortar pools não resolveria sozinho.

## Upload de textura no T2
- `CopyBufferToTexture` sobe ao GL **direto do staging** (só a caixa copiada). O pool da textura recebe apenas um espelho de
  CPU (vistas de CPU, WriteTexels). Escrita parcial não re-lê o pool. `GK_POOL_MIRROR_SKIP=1` (não escreve o espelho, `stop`
  se alguém precisar dele) + `GK_STAGING_DROP=1` (madvise do staging 0x14 consumido) estão no runtime do GK (`nvn_textures.h`,
  `nvn_replay.h`); ganho só ~110 MiB lá porque os pools 0x22/0xa2 são tocados por outro caminho.

## "Thrashing" que não era o bloqueio
- A carga com 2,1 GB de anon no RG43H (2 GB + zram 1,5 GB) tem quadros de até 24 s, mas termina em ~400 s.
  O que parava a rodada era `STOP INVALID_SAVE_CREATE`: o save do mundo (2,9 MB) passava do `SAVE_DATA_SIZE` de 1 MiB
  em `save.h`. Subir para 64 MiB → introdução e mundo carregam. **Em parada perto do fim da carga, leia o STOP do log
  antes de atacar memória.**
