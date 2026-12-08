# Adaptadores NextOS/Portlandia (9 Years of Shadows, Elderand, Berserk Boy): o que reaproveitar

- Escopo: zips de terceiros estudados em 06/12/2026 (`Downloads/9YEARSSHADOW.zip`, `ELDERAND.zip`, `BERSERKBOY.zip`), alvo R36S/RK3326.
  Só leitura dos scripts e fontes do adaptador; 9 Years e Elderand trazem assets do jogo no zip (não redistribuir, não copiar para nossos pacotes).
- Rotas: **9 Years** (Unity 2022.3.28f1) e **Elderand** (Unity 2021.3.45f1) = **APK Android** em host próprio (`ST_*`, bionic→glibc), não Switch.
  **Berserk Boy** = **Switch** base v0 (010024C01BAD0000, GameMaker YYC) em host próprio `berserkboy-nx` que mapeia os segmentos NSO + RomFS, GLES3.

## Memória no R36S (vale para Chained Echoes, Hades, Swords of Ditto)

- **Não mexem na zram0 do firmware.** `compat/session-zram.sh`: se RAM < 1,5 GB e swap < 512 MB, cria uma **zram extra por sessão**
  (`cat /sys/class/zram-control/hot_add` → `/dev/zramN`, disksize 512 MB, mkswap, swapon) e remove no fim (`swapoff` + `hot_remove`).
  Mais seguro que o nosso `swapoff`+`reset` da zram0 (não perde o que o sistema já tinha lá e não deixa o firmware alterado se o jogo cair).
- `compat/memory-session.sh`: durante o jogo `page-cluster=0`, `swappiness=100` (ou 60 no 9 Years), `min_free_kbytes>=16384`,
  `vfs_cache_pressure=50`; tudo restaurado no `trap EXIT`. `MALLOC_ARENA_MAX=2`.
- Elderand `memory_guard.c`: vigia MemAvailable; < 28 MB por 2 s → SIGUSR1 (o jogo faz `malloc_trim` + `UnloadUnusedAssets`); só mata
  com RAM e zram esgotadas (evita travar o kernel). Troca de bioma → `UnloadUnusedAssets` assíncrono + `malloc_trim(0)`.
- `page_warm.h`: lê ~32 MB de `libunity`/FMOD/banks em prioridade ociosa no título (para se livre < 140 MB) → menos falta de página no microSD.

## Relógios (port_clocks.py, RK3326)

- DDR 666 MHz **primeiro**, depois GPU 520 MHz, CPU até 1512 MHz; guarda térmica em estágios (82 °C CPU 1104 MHz, 85 °C GPU 300, 88 °C DDR 528;
  volta abaixo de 76 °C após 15 s). Salva e restaura governadores/mín/máx exatos. Nunca altera tensão.
- A conferir no nosso dArkOS do R36S antes de copiar a ideia: quais nós devfreq existem e o que o firmware já fixa.
- **Conferido e usado (07/12/2026, Olija no R36S):** a cópia do zip do Infernax (`Downloads/INFERNAX.zip` →
  `infernax/port_clocks.py`, sha256 `0c85246c…`) é outra versão: guarda 82 °C (GPU 400 + CPU volta ao máximo anterior),
  84 °C DDR 528, retoma abaixo de 78 °C após 45 s; CPU só sobe o máximo se o topo for ≤1296 MHz. dArkOS R36S tem `dmc`
  (`dmc_ondemand` 528–786) e `ff400000.gpu` (`simple_ondemand` 400–520): o script **fixa DDR em 666 (abaixo do 786 que o
  ondemand alcança)** e GPU em 520. Restauração exata conferida (governadores/limites antes = depois). Uso num launcher
  PortMaster com `$ESUDO`: `start`, `guard $$ &`, `restore` ao sair e no `trap EXIT` — `<ports>/olija/port/Olija.sh`.
  Atenção: o R36S chega a ~80 °C em 30 s de carga e a guarda recua a GPU para 400 e não volta mais (nunca fica 45 s
  abaixo de 78 °C); o kernel também derruba a CPU para 1008 MHz. Ganho medido junto com 30 fps (não separado):
  quadros >50 ms 130 → 79 em 170 s de fase (`<ports>/olija/experiments/2026-12-07-ritmo-relogios-quadros.md`).

## Gráficos/CPU (Unity APK, Mali-G31 r13p0)

- Mundo em 480x360 (escala 0,75) e UI em 640x480; FBO único com "zero-blit" 1:1 quando o canvas = painel; `glInvalidateFramebuffer`
  com cache de anexos (o driver r13p0 cai se o anexo não existe); estado GL sombreado (sem `glGet*` por quadro); clear único no FBO 0.
- Cache de binários de shader persistente, invalidado pela assinatura do driver.
- IL2CPP: GC Boehm desligado no meio da fase, coleta em troca de sala ou heap > 92 MB; `FindObjectsByType` com `SortMode.None`
  (patch verificado pelo prólogo); URP 2D sem HDR/bloom/sombras/MSAA; `targetFrameRate=60`, `vSyncCount=0`.
- FMOD → SDL a 44,1 kHz, ring SPSC, controle de taxa ±0,8% (sem estalos por deriva).

## Switch GameMaker YYC (Berserk Boy → aplicar no Crypt Custodian)

- Stubs ARM64 sem armadilha para `memset` (< 1 MiB) e leitura de `CNTVCT_EL0` (reescala 19,2 MHz da Switch); render nativo 640x360;
  cache de estado GLES; `glInvalidateFramebuffer`; afinidade 4 núcleos; pacer monotônico 60,0; áudio AudioOut sem underrun.
- Medido por eles no R36S Max: título 60, fases 35–54 fps (base 29–42). Nosso Crypt Custodian no R36S: fase ~29,5 fps, preso à CPU.

## Outros

- R3 (ou L3+R3) liga/desliga contador de FPS que sempre começa oculto; `capture.req` gera print sob demanda.
- Lock `/tmp/ports-android-display.lock` impede dois jogos disputando a tela.
- `native-graphics.sh`: no RK3326 kernel 4.4 aponta `libEGL/libGLESv2/libgbm` para a `libMali.so` do firmware num diretório em `/tmp`.

## Borderlands 2 (PS Vita → NextOS, estudado em 07/12/2026)

- `Downloads/BORDELANDS2.rar` (3,3 GB): **Vita** (eboot.bin + GXM), runtime fechado `bin/borderlands2-nextos` + `lib/libmk-nextos-gl.so.0`
  (mesma família do runtime GoW Vita), **GLES2/Mali-450**, shaders pré-traduzidos (`shaders-v36-*`, inclui vértice na CPU
  `libborderlands2-cpu-vertex.so`). O pacote traz dados do jogo: só estudo. Lido só `adapter/run-borderlands2.sh` e `nxport.json`.
- O que eles mediram (comentários do adaptador, no ".85"):
  - **Pista GL totalmente assíncrona** (`BORDERLANDS2_ASYNC=1`): 6,5 → 9,3 fps no jogo. É o mesmo corte de sobrepor jogo e replay
    que falta no torchlight2-nx (STATUS fase E).
  - Sem `glFlush` no meio do quadro no fim de cena/`sceGxmFinish`: 10,4 → 10,8 fps.
  - **Comparação com recuo**: buffers/texturas estáveis só são recomparados a cada 2, 4, 8 apresentações (12,5 → 1,6 MB/quadro, 4,3 → 5,7 fps).
    Serve a qualquer carregador que espelha memória da GPU convidada (T2/NVN `lazy-gpu-upload`, GXM).
  - Proteção de escrita por página (`MK_WRITE_WATCH`) ficou neutra: deixaram desligada.
  - Núcleo exclusivo do GL: as threads do pulseaudio saem do núcleo 3 durante a sessão (máscaras salvas e restauradas); +4 fps
    medido no Mali-450 (receita UMVC3/GoW). Mais isolamento de núcleos das threads do processo: +0,78 fps.
  - Distância de desenho em 1/4 por **config do próprio jogo** (Coalesced_INT alternativo via `BL2_PATH_OVERRIDE`, sem alterar o original)
    = perfil 640x360. Procure o equivalente nas configs do jogo antes de mexer no renderizador.
  - Pulam um único fragment shader por hash (planos pretos atrás do gelo), aprovado visualmente, com variável para desligar.
