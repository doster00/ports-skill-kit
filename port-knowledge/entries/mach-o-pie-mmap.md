# "Cannot start executable (mapping): AddressUnavailable" in a Mach-O loader

- Scope: BioShock (PortMaster, iOS IPA, `bioshock-loader.armhf`), RG52, dArkOS 1.8, Nov 2026.
- Cause: the Mach-O occupies 0x4000..0x306D000 and the kernel loads the PIE loader at 0x400000, inside that range.
- Fix: run the loader through `/lib/ld-linux-armhf.so.3 <loader>` (loaded at another address) and lower `vm.mmap_min_addr` 32768 → 16384
  during the game, restoring it on exit. Script: `<ports>/bioshock-fix/BioShock Setup Fix.sh`.
- Limit: the user has not confirmed the image on screen after this fix.
