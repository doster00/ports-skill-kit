# Quando parar: proteção, licença e ativação

- Hades (APK iOS/Netflix): o jogo carrega tudo e espera o evento "perfil Netflix conectado" → não contornado; o port seguiu por outro caminho do próprio APK.
- Battle Chasers (APK Crunchyroll Game Vault, pacote `com.crunchyroll.gv.*`): após o boot para na tela Crunchyroll
  (`subscriptionTier: unknown`); o jogo exige conta com assinatura → parado. Sinal na análise: pacote `com.crunchyroll.gv.`
  e strings `CrunchyrollLoginFlow`/`credentialsprovider` no metadata. Peça a edição da loja original do estúdio.
- OldBits Hub (I-Ninja, Black, RE4): `oldbits.json` com `lic`/`tk`/md5 do binário; fora do Hub encerra com `#5532`. Só `oldbits.env`; melhorias só pelo autor.
  O botão "Desligar" do Hub desativa o SSH permanentemente.
- PairIP/licensecheck em APK: **aviso, não bloqueio** (decisão do doster00, 06/12/2026). Distribuímos só a estrutura do port;
  o APK é de quem o fornece. Se ele tem PairIP, ou veio de um repack com a proteção já removida, a responsabilidade é de quem fez.
  O que segue proibido: **nós** escrevermos código que contorne proteção/licença, e incluir APK ou arquivo do jogo no pacote.
  `portgen` e `apkport` tratam `libpairipcore.so`/`com/pairip` como aviso (portgen antes bloqueava: `portgen.py.before-pairip-aviso`).
  Poly Bridge 3 foi parado pela regra antiga e pode ser retomado.
- Para registrar a origem: repacks com PairIP removido nas libs nativas trazem `Pairip removed by geokar's tool` em
  `libunity.so`/`libil2cpp.so` (BALL x PIT APKVISION). `grep -a -o '.\{0,60\}pairip.\{0,60\}' lib/arm64-v8a/lib*.so`.
  Um APK original da Play com PairIP nativo pode não rodar no loader (precisa da VM Java); não verificado.
- Animal Well "APK de fã" = emulador de Switch que baixa jogo e chaves: recusado.
- Aceitável: trocar plataforma Steam/GOG por "sem loja" quando o jogo trava por falta do cliente (UnderMine, Children of Morta),
  stubs de `steam_api` sem checagem de licença.
- Recompilação que exige disco: confira o hash do executável contra o esperado (NSMBW rejeitou dump modificado).

## Play Integrity em Unity IL2CPP (No Place for Bravery, 08/12/2026)
- Sinal no log do loader: `NullReferenceException: Play Core returned null IntegrityManager` em
  `PlayIntegrityManager.RequestIntegrityTokenCo`, seguido de "Unity requested render-loop stop" e volta ao ES.
- Confirme no `global-metadata.dat` (strings perto de `PlayIntegrityManager`): `SendTokenToBackend`/`VerifyToken` =
  validação online no servidor do estúdio. É licença/integridade: **parar o port, não usar DTR_NOOP nem patch**.
- Dá para checar antes de instalar: procure `PlayIntegrityManager`/`Google.Play.Integrity` no metadata do APK.
