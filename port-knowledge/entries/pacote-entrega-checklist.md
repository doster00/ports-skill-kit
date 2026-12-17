# Pacote que funciona aqui e falha em outro firmware ou na mão de outra pessoa: checklist de entrega

- **Escopo:** guia do Mega (PC → ARM Linux, rev. 17/11/2026; R36S, RG351P; ArkOS4Clone, dArkOS e variantes, AmberELEC,
  muOS, ROCKNIX, Knulli). Vale para qualquer port que vá para outra pessoa. Complementa as regras do `AGENTS.md` do hub,
  como BYO-DATA, crédito doster00 e não contornar proteção.
- **Como reconhecer:** "não aparece log", o jogo trava ao sair no muOS, um helper quebra com `LD_LIBRARY_PATH`, o
  caminho `/roms2/ports` não é achado, a nova versão perde o save ou o README promete opção que não existe.
- **Launcher e ambiente:**
  - Ache a pasta pelo próprio script, sem fixar `/roms/ports` (`/roms2/ports`, `/mnt/mmc/ports` também existem).
    Ponha aspas nos caminhos.
  - `LD_LIBRARY_PATH` e bibliotecas privadas só na invocação do jogo. Revise o ambiente depois do `control.txt` do
    PortMaster.
  - Não empacote SDL2 própria nem troque bibliotecas do sistema. Distribua lib privada só com necessidade demonstrada.
  - Sem `/dev/shm` e sem symlink no cartão (ver `exfat-cartao.md`).
  - Swap ou zram não pode ser requisito (ver `memoria-1gb.md`).
- **Orientação do painel (obrigatório em todo port, regra de 15/12/2026):** o RG52 Mini tem painel DSI em **retrato
  720x1280**; outros aparelhos (RG43H, R36S) são paisagem. Um launcher testado só no RG43H sai **de pé no RG52**
  (Torchlight 1, 15/12/2026). Antes de entregar, responda por escrito no `STATUS.md` do port:
  1. Como o jogo apresenta? SDL2 do sistema e Vulkan com a camada `VK_LAYER_DARKOS_rotate` giram sozinhos;
     **SDL3 estático/kmsdrm, EGL/GBM próprio, DRM direto e front Vulkan próprio NÃO giram**.
  2. Se não gira: o launcher detecta painel em retrato (modo DRM com altura > largura, ou `DISPLAY_HEIGHT > DISPLAY_WIDTH`
     antes da troca do PortMaster) e aplica o giro da rota: `rg52rot.so` (LD_PRELOAD, SDL3/EGL+GLES; usar a cópia
     corrigida do NSMBW), preload DRM (NFS Carbon) ou `front_rot` (Vulkan, Absolum) —
     ver `rg52mini-sdl3-kmsdrm-rotation.md`. Em aparelho paisagem o launcher não muda nada.
  3. Sem RG52 para testar: escreva "RG52 não testado (orientação)" no README e no `STATUS.md`, nunca "funciona no RG52".
- **Saída (SELECT+START nas duas ordens):** pedir saída normal, esperar com prazo, forçar só o PID certo, encerrar os
  helpers da execução, liberar áudio e vídeo, restaurar só o que o launcher mudou e voltar ao menu. `DL_GAME_EXIT=0` só
  prova o retorno do processo: o aparelho ainda pode travar na limpeza. Registre marcos antes e depois de cada etapa.
  Evite `pkill` genérico. Ver `select-start-saida.md`.
- **Áudio:** descubra o cartão em vez de assumir `hw:0,0`. No muOS houve casos de parar PipeWire/WirePlumber e usar
  ALSA, restaurando na saída. Teste os botões físicos de volume com o jogo aberto.
- **Dados e saves:** a importação vai para uma área temporária, recusa `..` e caminhos absolutos, valida, preserva saves
  e só então promove. Um marcador antigo de extração pode impedir que recursos corrigidos sejam regerados: migre.
- **Pacote:**
  - Documentação dentro da pasta do port (`README-LEIAME.txt`) e um único `changelog.txt` cumulativo, nada de nota por
    ajuste.
  - Até 3 logs rotacionados, sem contador por quadro.
  - `config.txt` só com opções implementadas, lido por parser restrito (nunca `source`).
  - `Jogo-testNN.zip` e `Jogo-testNN-source.zip` separados, com a mesma versão.
- **Relato:** no README, separe o que foi confirmado no aparelho, o que foi relatado e o que está pendente. Iniciar
  num firmware não prova os outros. Patch de tester: compare o inventário e os hashes antes de integrar.
- **Fonte:** `../ref/mega-guia-compat-pc-arm-linux.md` (seções 3, 6, 10, 11, 15, 16, 19, 20).
