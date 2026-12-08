# pmunity rota apk: SIGSEGV ao carregar plugin com `.bss` em LOAD próprio, e chamadas Java com nome de classe com pontos

- Escopo observado: RG43H Pro (RK3562), dArkOS rg43h 1.13 (glibc 2.41); pmunity wild1walker origin/main `2c02e5b1`
  (01/12/2026), rota `apk`, `ua_host64`; DREDGE Android 1.5.18, Unity 2021.3.45f2 IL2CPP arm64. Data: 01–02/12/2026.

## 1. SIGSEGV em `memset` dentro de `so_dlopen` (plugin com segmento só de `.bss`)

- Como reconhecer: logo após "Locale en-US" do IL2CPP, `SIGSEGV code 2 (SEGV_ACCERR)`; a pilha simbolizada com
  `ua_host.debug` (`runtime/host/out/arm64/`, o `ua_host` distribuído é stripped) dá `memset` ← `so_dlopen`
  (`loader/so_loader.c`) ← `load_library` (`host/ua_host.c`) ← `System.load` (`jni/up_android.c`). `x2` = bytes até o fim
  da página; endereço = base + `p_vaddr` do último LOAD.
- Causa: plugins ligados por lld novo (ex.: `libAdaptivePerformance*.so` do pacote Adaptive Performance) têm um PT_LOAD
  RW **só de `.bss`** (`filesz 0`, `memsz > 0`) numa página própria. `map_segments` só mapeia `p_filesz > 0`; o zero-fill
  fazia `memset(file_end…)` numa página ainda PROT_NONE. O linker do Android mapeia páginas anônimas.
- Teste que distingue: `readelf -lW lib.so` — LOAD com `FileSiz 0x000000` e `MemSiz > 0`; o endereço da falha bate com
  `base + p_vaddr` desse segmento.
- Correção (local, não está no upstream): com `filesz == 0` e página não pertencente ao segmento anterior, mapear anônimo
  desde `PAGE_DOWN(seg)`; só fazer o `memset` quando a página já está mapeada. Patch:
  `<ports>/dredge/src/pmunity-dredge-fixes.patch` (parte `so_loader.c`).
- Resultado: com a correção o DREDGE passou do carregamento das libs, fez a rodada de aprendizado (RSS ~465 MB) e desenhou a
  tela de carregamento a 31 fps em 1024x768.

## 2. Chamada Java "UNIMPLEMENTED" apesar de o pmunity ter a resposta (nome de classe com pontos)

- Como reconhecer: no `log.txt`, `UNKNOWN static method X.m(Lcom.unity3d.player.UnityPlayerActivity;)Ljava/lang/Object; (placeholder)`
  seguido de `UNIMPLEMENTED call …` para um método que `runtime/jni/up_services.c` registra com tipos oficiais
  (`Landroid/app/Activity;`). No DREDGE: `PlayGames.getGamesSignInClient` → C# espera o login para sempre → **carregamento infinito**.
- Causa: o `AndroidJNIHelper.GetSignature` da Unity nomeia um `AndroidJavaObject` pelo `getClass().getName()` (com
  **pontos**). `fj_method_compatible` já aceita tipos compatíveis (subclasse, Object), mas `type_is_sub` procurava a classe
  com pontos e não achava. O Java real aceita.
- Correção (local): normalizar `.`→`/` em `type_is_sub` e comparar `.`/`/` como iguais em `type_fit` (`jni/fakejni.c`).
  Mesmo patch acima. Binário `ua_host64` com as duas correções: sha256 `c3c1a1b2…3411053` (`<ports>/dredge/build/ua_host64-fix2`).
- Estado: **confirmado no RG43H** (02/12/2026): o log mostra "Play Games: a sign-in client made…" e o C# recebe o status do login.

## 3. Login Play Games com InternalError trava jogos que tratam erro como exceção

- Como reconhecer: `[…] Authenticate Status: InternalError` e nada depois; tela de carregamento continua desenhando
  (fps normal), thread `Loading.Preload` parada. No DREDGE, `GoogleSignInStrategy.TrySignInAsync` faz
  `throw new Exception("… Internal Error")` dentro do async quando o status é 1; a exceção é engolida e o callback de
  conclusão nunca roda. Só `Canceled` (2) segue.
- Causa: `up_services.c` dava Task **falhada** em `GamesSignInClient.isAuthenticated/signIn` (= celular sem Play Games);
  o plugin GPGS mapeia falha → InternalError, sucesso com `isAuthenticated()==false` → Canceled.
- Correção (local): Tasks do fakejni com `res` e sem `ex` são bem-sucedidas (`isSuccessful`, `getResult`,
  `addOnSuccessListener` → `onSuccess(res)`, `addOnFailureListener` não chama); `isAuthenticated`/`signIn` devolvem Task
  bem-sucedida com `AuthenticationResult.isAuthenticated()=false` (= Play Games presente, sem conta). Mesmo patch acima.
  O teste `runtime/jni/test/test_unityplayer.c` (bloco "Play Games v2") ainda espera a falha: atualizar antes de enviar.
- Como achar o caso noutro jogo: Il2CppDumper (`DOTNET_ROLL_FORWARD=Major` no .NET novo) + desmontar o `MoveNext` do
  async de login (llvm-objdump no WSL; nomes dos `bl` pelo `script.json`).
- Resultado: DREDGE chegou ao menu principal (`ua_host64` sha256 `f551cdf5…`).

## Limites
- Os dois são bugs gerais do runtime, não do jogo: valem para qualquer APK Unity da rota `apk` com plugins desse layout ou
  chamadas `AndroidJavaClass` passando objetos. Conferir se o upstream já corrigiu antes de reaplicar o patch.
- Recompilar o runtime sob QEMU leva ~12–15 min (só `jni` + `host`); `ua_host.debug` é o arquivo para simbolizar.

## Fonte
`<ports>/dredge/STATUS.md`; logs `/tmp/dredge-m1`, `/tmp/dredge-m2` no RG43H (voláteis); captura `captures/now1.png`.
