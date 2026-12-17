# Atlas incorreto após cópias do EFB

Quando dois backends GX desenham o mesmo terreno com texturas diferentes, compare o endereço convidado, formato, dimensões e hash dos bytes GX do draw. Faça readback RGBA8 do recurso realmente vinculado e compare com a decodificação em CPU. No Dawn, a sonda precisa reservar `CopySrc` na criação e reter o handle do draw até a leitura. No GLES, confira o ID da textura vinculada e a orientação das linhas.

Registre endereço de destino, stride e retângulo de cada cópia EFB que cai no atlas. Compare os hashes dentro e fora dos retângulos para distinguir alterações localizadas de conteúdo divergente no restante da textura. A seleção do alvo no frontend precisa de comprovação adicional dos texels escritos no backend.

No NSMB Wii, Mundo 1-2 no RG43H, o Dawn repetiu o hash da decodificação CPU e o VGX divergiu com os mesmos bytes GX. O rastro encontrou seis retângulos internos iguais nos dois backends. Nenhuma cópia registrada começou na base do atlas. O rastro Dawn cobria somente candidatas a patch na GPU.

Sondas e logs no diretório local `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/`. Use `build-pa1-efb.sh` para reproduzir a instrumentação e `compare-pa1.py` para parear os registros do draw.

No teste com máscara no RG43H, o VGX conservou fora dos retângulos o hash do upload anterior (`00447c40c4932dcf`). A decodificação da RAM no primeiro draw deu `afb349c72245f6d1` com a mesma máscara. O hash integral mudou entre upload e draw. Pareie pelo endereço convidado, ID do recurso e nome GL, e compare o último upload anterior ao draw. Para reproduzir, use `build-pa1-mask.sh`, `run-pa1-mask-on-rg43h.sh` e `collect-pa1-mask.sh` no diretório acima. A coleta gera somente hashes. O teste seguinte é obrigar a revalidação do atlas na transição de área.

O A/B confirmou que revalidar no primeiro draw, passando direto pela resolução completa do slot e desconsiderando os atalhos de geração e época para o cálculo do hash, reenfileira os texels corretos. No RG43H, o hash externo passou a `afb349c72245f6d1` e a captura KMS confirmou o terreno correto. A sonda prova a retenção de conteúdo antigo sem isolar qual atalho a causou. Reproduza com `build-pa1-revalidate.sh`, `run-pa1-revalidate-on-rg43h.sh` e `collect-pa1-revalidate.sh` no diretório acima. A coleta KMS produz RGB24 de 1024×768, conversível com `tools/device/raw2png.py`.

## A/B nulo: confira se a opção chega ao código (15/12/2026, NSMBW)

`GXV_TEXTRUST=0/verify` do VGX só agem em `InvalidateAllTextures()`, que nunca era chamada porque `WriteBP` descartava o BP 0x66
(`GXInvalidateTexAll`). Dois A/B "sem efeito" eram nulos. Antes de descartar uma hipótese por uma variável de ambiente,
procure (grep) quem chama o código que ela controla, ou registre no log um contador de que o caminho rodou.
Correção e candidato: `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/build-texinv.sh`. Resultado: com o 0x66 ligado e `GXV_TEXTRUST=verify`, o log apontou a textura alterada sem aviso (atlas 1024x1024 RGB5A3) e a reenviou; terreno ok no aparelho.
