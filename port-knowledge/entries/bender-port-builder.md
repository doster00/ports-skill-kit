# Ports do "Bender Port Builder" (terceiros): por que travam o PortMaster e o que aproveitar

- Escopo: port de Greak: Memories of Azur 1.2.10 (APK APKVision, Unity 2022.3.62f2 IL2CPP arm64), Bender 2.7.171,
  alvo R36S/ArkOS-dArkOS. Análise só de leitura em 06/12/2026; não rodado em aparelho nosso.
- Como reconhecer: pasta com dezenas de `BENDER_*_FIXnn.txt`, `unity_probe.aarch64`, `unity_probe_source/unity_probe.c`
  (~17 mil linhas), `audio_bridge/libOpenSLES.so`, `BENDER_INFO/`. O pacote traz `base.apk` + `unity_payload` (dados do jogo).

## O que no launcher (`.sh`) pode travar o PortMaster/ES

1. **Menu de perfis a cada abertura** (`bender_unity_options`): `PortMasterDialogInit` → `PortMasterDialogResult` →
   `PortMasterDialogExit`. No dArkOS o Exit mata só o `sudo`; o pugwash continua vivo e disputa tela/entrada com o jogo
   (ver [pm-message-pugwash.md](pm-message-pugwash.md)). Desligar: `SELECTOR=0` em `BENDER_UNITY_RUNTIME.cfg`.
2. **Saída com erro**: qualquer RC≠0 chama `pm_message` (abre pugwash de novo) e depois roda `pm_finish` em subshell,
   **matando-o após 1,5 s**. Se o pm_finish morre no meio, sobram pugwash/gptokeyb e `/dev/shm/portmaster/pm_*`
   → ES/PortMaster não volta. É a causa mais provável do "trava o PortMaster".
3. **Mexe na zram do sistema e não desfaz** (FIX175): em aparelho ≤1,2 GB faz `swapoff /dev/zram0`, `reset`, recria com
   1536 MiB e põe `vm.swappiness=100`; `auto_cleanup=0` (fica até reiniciar). `swapoff` com páginas na zram pode demorar;
   swappiness 100 + zram grande pode deixar o console "congelado" sob pressão. Desligar: `BENDER_MEMORY_RESCUE=off`.
   Nossa regra é a oposta: zram extra por sessão via `hot_add`, sem tocar a do firmware
   ([adaptadores-nextos-licoes.md](adaptadores-nextos-licoes.md)).
4. **Volume a 100%**: `amixer sset Playback unmute 100%` e `'Playback Volume' 100%` no RK817 a cada abertura.
5. **Rede**: `curl` para `connectivitycheck.gstatic.com` antes do jogo (até 7 s sem Wi-Fi).
6. Gptokeyb é iniciado 1 s depois do jogo, por nome do processo; START+SELECT só funciona se o gptokeyb subiu.

Correção mínima para quem já tem o port: `SELECTOR=0` no cfg; no `.sh`, `BENDER_MEMORY_RESCUE=off`, remover o bloco
FIX81 de volume e o preflight de rede, e trocar o `( pm_finish ) & … kill -KILL` por `pm_finish` simples.

## O loader (`unity_probe.c`) — o que serve e o que não copiar

- Carrega `libil2cpp/libunity/libmain` com mmap anônimo **RWX + memcpy** (sem mapear do arquivo): ~65 MB de `.so`
  viram RAM não descartável. Nós preferimos mapear do arquivo ([memoria-1gb.md](memoria-1gb.md), filemap).
- Ideias aproveitáveis para `unity6-gles3`/portgen (9 Kings, Children of Morta APK, DREDGE, Battle Chasers):
  - Choreographer Java (`postFrameCallback`) atendido por thread assíncrona a 16,6 ms, que **pausa após 120 callbacks
    sem progresso de render** (evita tela preta com UnityMain esperando em `pthread_cond_wait`; FIX89→90).
  - `pthread_attr_setstacksize`: tamanho do guest é mínimo, só aumenta em EINVAL (FIX67).
  - `dl_iterate_phdr` próprio expondo os módulos mapeados à mão para o unwinder do libil2cpp (já temos equivalente).
  - TrustManager/X509 com CAs do sistema entregues ao UnityTLS sem "aceitar tudo" (FIX71).
  - OpenSL ES → SDL2 (`bender_opensles.c`, 565 linhas) e FMOD → SDL2 QueueAudio.
  - `nativeLowMemory` repetido quando `MemAvailable` < 96 MiB (FIX168/177).
- Não copiar: offsets fixos de um libil2cpp específico (ex. `0x1b670b4`), bypass de pós-efeito/assinatura de Dead Trigger 2
  (FIX81/83 devolvem o hash de assinatura original = contorno de verificação, fora da nossa regra), e os ~100 "fixes"
  acumulados de outros jogos que rodam em todo port.
