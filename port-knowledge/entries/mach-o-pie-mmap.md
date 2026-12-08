# "Cannot start executable (mapping): AddressUnavailable" em loader de Mach-O

- Escopo: BioShock (PortMaster, IPA iOS, `bioshock-loader.armhf`), RG52, dArkOS 1.8, nov/2026.
- Causa: o Mach-O ocupa 0x4000..0x306D000 e o kernel carrega o loader PIE em 0x400000, dentro da faixa.
- Correção: rodar o loader por `/lib/ld-linux-armhf.so.3 <loader>` (carregado em outro endereço) e baixar `vm.mmap_min_addr` 32768 → 16384
  durante o jogo, restaurando ao sair. Script: `<ports>/bioshock-fix/BioShock Setup Fix.sh`.
- Limite: imagem na tela não foi confirmada pelo usuário depois dessa correção.
