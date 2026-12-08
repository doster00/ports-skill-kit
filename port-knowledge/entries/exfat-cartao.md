# Partição de ROMs em exFAT: o que quebra

- Escopo: todos os consoles com dArkOS/ArkOS (`/roms`, `EASYROMS` no Windows).
- Sem symlinks nem bit `+x`: o launcher faz `chmod`; links do port vão para `/tmp`; Wine/box em ext4 (loop ou rootfs).
- `rm -rf` pode falhar com "Directory not empty" (setup do BioShock): tornar a remoção tolerante e repetir.
- Queda de energia durante gravação grande deixou `/roms` "not properly unmounted" e o kernel remontou só leitura.
  Reparo: parar ES (e forceclose), `umount /opt/system/Tools` (bind de `/roms/tools`), `umount /roms`, `fsck.exfat -y`, montar de novo.
- Desligar no botão suja a partição: o Windows pede verificação; `chkdsk /f` só limpa o bit.
- Swap em arquivo de loop no exFAT travou o R36S.
- Gravar arquivos grandes: `dd oflag=dsync` (prefixo do Diablo II) e bateria carregada.
