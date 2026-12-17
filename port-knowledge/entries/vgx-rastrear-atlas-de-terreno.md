# Rastrear atlas de terreno no VGX

Em New Super Mario Bros. Wii, o arquivo Pa1 RGB5A3 tem 512 KiB. O draw do terreno no Mundo 1-2 usa um atlas RGB5A3 de 1024×1024, que ocupa 2 MiB. Filtrar draws pelo tamanho e pela assinatura do arquivo do disco perdeu o recurso real.

Confirme fase e área, depois inventarie os descritores usados pelos draws antes de escolher o alvo do readback. Registre endereço convidado, formato, dimensões, ID do recurso e hash da memória convidada. Compare a captura de tela com o hash do recurso lido da GPU para localizar a divergência.

Scripts e patches em `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/`. `run-pa1-on-rg43h.sh` abre um perfil isolado e copia o cache Dawn para evitar recompilar parte dos shaders. `hash-live-pa1.py` lê os descritores do log e imprime hashes das texturas RGB5A3 em RAM.
