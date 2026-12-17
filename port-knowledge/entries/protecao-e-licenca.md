# Quando parar: proteção, licença e ativação

- Hades (APK iOS/Netflix): o jogo carrega tudo e espera o evento "perfil Netflix conectado" → não contornado; o port seguiu por outro caminho do próprio APK.
- Battle Chasers (APK Crunchyroll Game Vault, pacote `com.crunchyroll.gv.*`): após o boot para na tela Crunchyroll
  (`subscriptionTier: unknown`); o jogo exige conta com assinatura → parado. Sinal na análise: pacote `com.crunchyroll.gv.`
  e strings `CrunchyrollLoginFlow`/`credentialsprovider` no metadata. Peça a edição da loja original do estúdio.
- Minishoot' Adventures (APK SoulGame, Unity 6000.3, 09/12/2026): título só com botão LOGIN do Google Play Games; o menu de título
  vem depois de `OnLoginSucc`. O loader entrega login cancelado (`ST_PLAY_GAMES_OFFLINE=1`, como no DREDGE) e o jogo não passa →
  parado. Ser "offline" é aceitável; **simular login bem-sucedido não**. Sinal na análise: `LoginMenu`, `LoginMenuAllowsTitleMenu`,
  `OnLoginSucc`, `HideLoginMenu` no metadata. Teste rápido: o log mostra `[GPGS] ... status=Canceled` e a tela não sai do LOGIN.
- OldBits Hub (I-Ninja, Black, RE4): `oldbits.json` com `lic`/`tk`/md5 do binário; fora do Hub encerra com `#5532`. Só `oldbits.env`; melhorias só pelo autor.
  O botão "Desligar" do Hub desativa o SSH permanentemente.
- PairIP/licensecheck em APK: **aviso, não bloqueio** (decisão do doster00, 06/12/2026). Distribuímos só a estrutura do port;
  o APK é de quem o fornece. Se ele tem PairIP, ou veio de um repack com a proteção já removida, a responsabilidade é de quem fez.
  O que segue proibido: **nós** escrevermos código que contorne proteção/licença, e incluir APK ou arquivo do jogo no pacote.
  `portgen` e `apkport` tratam `libpairipcore.so`/`com/pairip` como aviso (portgen antes bloqueava: `portgen.py.before-pairip-aviso`).
  Poly Bridge 3 foi parado pela regra antiga e pode ser retomado.
- Para registrar a origem: repacks com PairIP removido nas libs nativas trazem `Pairip removed by geokar's tool` em
  `libunity.so`/`libil2cpp.so` (BALL x PIT APKVISION). `grep -a -o '.\{0,60\}pairip.\{0,60\}' lib/arm64-v8a/lib*.so`.
  Um APK original da Play com PairIP nativo pode não rodar no loader: **verificado** no Reckless Getaway 2 (abaixo).

## PairIP nativo: relocações escondidas (Reckless Getaway 2, 08/12/2026)
- Diferente do PairIP só do lado Java: a `.so` do jogo tem `DT_INIT` num PT_LOAD R+E de 4 KB injetado, que chama
  `ExecuteProgram` (libpairipcore) com o endereço-base. Parte das relocações foi **retirada** e os valores embaralhados no
  arquivo (RG2: 44 de 162 `TObjectCreator` sem relocação no ponteiro de nome; só 1.601 RELATIVE para 13 MB de C++).
  O `.text` não é cifrado (zlib normal), por isso o `apkport analyze` não acusa.
- Sintoma no loader: tudo carrega (construtores, `android_main`, contexto GLES) e cai bem depois com SIGSEGV lendo um
  ponteiro lixo (`0xb3d4…`) em dado estático. Com a `libpairipcore.so` original sem alteração, `ExecuteProgram` volta e
  **não muda nenhum byte** (sem a VM Java/JNI_OnLoad dela). Fazer funcionar = satisfazer as checagens dela ou recriar os
  ponteiros à mão = contornar → **parar**. Saída: a mesma versão sem PairIP nativo (outra loja/build) fornecida pelo usuário.
- Detecção antes de começar o loader: `<ports>/recklessgetaway2/scripts/pairip-native-check.sh <lib.so>` (WSL):
  import `ExecuteProgram` + `DT_INIT` em segmento executável pequeno ⇒ PairIP nativo provável.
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

## Repack APKVision pode vir incompleto (Sifu, 08/12/2026)
- APK grande "MOD" da APKVISION não garante o jogo inteiro: `assets/bundle<versionCode>.json` lista os asset packs
  (Play Asset Delivery) que o próprio repack **baixa à parte** de `dl.apkvision.org` (`archives[].members[].path`, tamanho, sha256).
  No Sifu o APK de 1,36 GB só tinha `pakchunk0` (no `assets/main.obb.png`, que é um zip de OBB); faltavam 39 paks, 7,3 GB.
- Conferir antes de prometer teste: `unzip -p jogo.apk 'assets/bundle*.json'` e somar `unpacked_bytes`. Não baixar os packs:
  o jogo completo vem do usuário. Mod menu aparece como `.so` extra (`libNotlib.so`, `lib<hex>.so`) + `assets/not.json`.

- 15/12/2026 (decisão do doster00): APK Netflix Games, inclusive "patched" sem a ativação, é **aviso**, como PairIP. Distribuímos só a estrutura; o APK é de quem o fornece. Não removemos nós mesmos a checagem de um APK íntegro. Primeiro caso: Stranger Things 1984.
