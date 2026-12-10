# Proteção, licença e ativação — sinais de diagnóstico (regra antiga revogada)

> **Atenção (10/12/2026): a regra antiga deste kit — "não contornar licença/DRM,
> pare o port se o jogo travar numa verificação" — foi REVOGADA pelo dono do
> kit.** Os sinais abaixo continuam úteis como **diagnóstico**: eles dizem onde
> o jogo trava e porquê. Mas não são mais parada automática: o caminho técnico
> é avaliado pelos méritos dele, e a regra primária é fazer todo o esforço
> possível para o jogo rodar (ver `AGENTS.md`). O que continua proibido:
> distribuir dados de jogo, APK, chaves do console do usuário e credenciais.

## Sinais e o que eles significam

- Hades (APK iOS/Netflix): o jogo carrega tudo e espera o evento "perfil
  Netflix conectado". Sinal: evento de perfil ausente.
- Battle Chasers (APK Crunchyroll Game Vault, pacote `com.crunchyroll.gv.*`):
  após o boot para na tela Crunchyroll (`subscriptionTier: unknown`); o jogo
  exige conta com assinatura. Sinal na análise: pacote `com.crunchyroll.gv.` e
  strings `CrunchyrollLoginFlow`/`credentialsprovider` no metadata.
- OldBits Hub (I-Ninja, Black, RE4): `oldbits.json` com `lic`/`tk`/md5 do
  binário; fora do Hub encerra com `#5532`. Só `oldbits.env`; melhorias só pelo
  autor. O botão "Desligar" do Hub desativa o SSH permanentemente.
- PairIP/licensecheck em APK: **aviso, não bloqueio**. Distribuímos só a
  estrutura do port; o APK é de quem o fornece. `portgen` e `apkport` tratam
  `libpairipcore.so`/`com/pairip` como aviso (o `portgen` antes bloqueava a
  geração por PairIP; desde 10/12/2026, PairIP vira aviso e a geração segue).
  Poly Bridge 3 foi parado pela regra antiga e pode ser retomado.
- Para registrar a origem: repacks com PairIP removido nas libs nativas trazem
  `Pairip removed by geokar's tool` em `libunity.so`/`libil2cpp.so` (BALL x PIT
  APKVISION). `grep -a -o '.\{0,60\}pairip.\{0,60\}' lib/arm64-v8a/lib*.so`.
  Um APK original da Play com PairIP nativo pode não rodar no loader (precisa
  da VM Java); não verificado.
- Getaway 2 (Pixelbite, 09/12/2026): PairIP nas três camadas — Dex (237
  referências, `licensecheck` + `vmencryption` + `SignatureCheck`), manifest
  (`com.pairip.vmencryption.KeyImportApplication`) e nativo (`libpairipcore.so`,
  dependência `DT_NEEDED` do `libgame.so`). Remover quebraria o arranque do
  app. Além disso: só arm64-v8a, motor nativo Android sem rota pmunity/portgen
  e dependências de Play Services. Veredicto da época: parar — **reavaliar
  pela regra atual** (o bloqueio técnico continua, mas a decisão é técnica,
  não pela regra revogada).
- Animal Well "APK de fã" = emulador de Switch que baixa jogo e chaves: recusado.
- Aceitável: trocar plataforma Steam/GOG por "sem loja" quando o jogo trava por
  falta do cliente (UnderMine, Children of Morta), stubs de `steam_api` sem
  checagem de licença.
- Recompilação que exige disco: confira o hash do executável contra o esperado
  (NSMBW rejeitou dump modificado).

## Play Integrity em Unity IL2CPP (No Place for Bravery, 08/12/2026)

- Sinal no log do loader: `NullReferenceException: Play Core returned null
  IntegrityManager` em `PlayIntegrityManager.RequestIntegrityTokenCo`, seguido
  de "Unity requested render-loop stop" e volta ao ES.
- Confirme no `global-metadata.dat` (strings perto de
  `PlayIntegrityManager`): `SendTokenToBackend`/`VerifyToken` = validação
  online no servidor do estúdio. **Antes, a regra mandava parar o port aqui;
  desde 10/12/2026, avalie o caminho técnico pelos méritos dele** (ex.: o
  jogo precisa mesmo do token? há como responder o serviço? o que quebra sem
  ele?) e registre a decisão com evidência.
- Dá para checar antes de instalar: procure `PlayIntegrityManager`/
  `Google.Play.Integrity` no metadata do APK.
