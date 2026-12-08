# Recomp lento em A35/A53: gargalo de busca de instruções, PGO ajuda

- Escopo: NSMBW WiiCompiled (106 MB de código) no R36S, nov/2026.
- Reconhecer: CPU em 100% numa thread, micro-otimizações de funções quentes "no ruído". `perf stat`: IPC 0,27, L1I 30 faltas/mil instruções.
- Teste: `perf stat -e instructions,cycles,L1-icache-load-misses,l2d_cache_refill`. IPC baixo + L1I alto = código grande demais, não função específica.
- Resultado: PGO (clang, perfil do usuário jogando) 17,0 → 19,3 img/s (+13%), L1I 33,5 → 25,1/mil. Layout quente/frio do lld e frameskip: sem ganho.
- Detalhes: `__llvm_profile_write_file` é oculta → `pgodump.so` (LD_PRELOAD, SIGUSR1). Scripts em `<ports>/nsmbw-recomp/rg43h/vgx-tools/`, seção 0.11 do `ESTADO-VGX.md`.
- **Runtime Wiicompiled em AArch64 (NSMBW, Mario Kart Wii e derivados):** `GuestFlat::RequiresCheckedAccess()`
  é uma global (tamanho de página do kernel) testada em todo `FlatRead*/FlatWrite*`, com o caminho lento inline
  por acesso. Com kernel de página 4 KiB (`getconf PAGESIZE`), compile com `-DMKW_GUEST_FLAT_FIXED_PAGE_SIZE=1`
  e ponha uma checagem de página no início: NSMBW 115 → 77 MB de binário, código 87 → 49 MB, +2,8% no título
  do R36S (29/11). O PGO por IR precisa de perfil novo depois disso (o hash inclui o pré-inlining).
  Para testar uma flag compilando um arquivo isolado: `clang -include cmake_pch.hxx` usa sozinho o `.pch` que
  está ao lado do `.hxx` e ignora o `-D`; copie o `.hxx` para outro lugar. Detalhes: `ESTADO-VGX.md` 0.13.
- Também vale: lógica presa ao quadro deixa o jogo em câmera lenta (ver `r36s-vgx-logica-frameskip.md`); interpolação de quadros ligada no menu derrubou tudo.
