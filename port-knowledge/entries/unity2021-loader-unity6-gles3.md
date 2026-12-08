# Unity 2021.3 IL2CPP no loader `unity6-gles3` (DREDGE, 03/12/2026)

## Loading eterno no New Game / controle ignorado: Firebase Analytics
- DREDGE, RG43H, 03/12/2026. Sem `libFirebaseCppApp` carregada, a 1ª chamada de analytics lança
  `EntryPointNotFoundException SWIGRegisterExceptionCallbacks_*`; lançada dentro de um evento do jogo, corta o resto
  da cadeia (save gravado, cena nunca carrega). Correção: `DTR_NOOP=AnalyticsManager::OnXxx:n,...` (métodos void do
  jogo, classe própria dele). Depois disso o direcional passou a navegar o menu (causa provável: `OnInputChanged`; não isolada).
- Achar a exceção sem log: gdb com breakpoint na função chamada por `il2cpp_raise_exception` (x0 = exceção; klass em +0,
  nome em klass+0x10, mensagem `System.String` em +0x18). Uprobes não pegam: este loader mapeia o `.so` como rwx.
  Script: `<ports>/dredge/scripts/gdb-il2cpp-exc.py`.

- `unity6-gles3` roda Unity 2021.3 (GLES3, RG43H); não é só 2022+. Trocar o pacote com `licenses/patch-package.py`.
- O `dtr-loader` tem uma única referência ao pacote fixo (dá para trocar: `ports/dredge/scripts/patch-package-dtr.py`),
  mas não trata o Play Games e caiu com ponteiro nulo.
- Tela de carregamento eterna após `TrySignInAsync Have an instance`: o AndroidJavaProxy da Unity 2021 lê
  `UnityPlayerActivity.mUnityPlayer`; o loader devolve null e a exceção some no async. O adaptador devolve a Activity
  (`ports/dredge/src/dtr-adapter-munityplayer.patch`) e o loader entrega o `isAuthenticated=false` (`ST_PLAY_GAMES_OFFLINE=1`).
- `BillingClient.newBuilder -> 0` trava o carregamento: `ST_NONNULL_OBJECT_FALLBACK=1` deixa o faturamento sem resposta.
  Não forçar compra nem entitlement.
- O loader normaliza assinaturas JNI com pontos: não "corrigir" a tabela dele.

## P/Invoke em lib própria do jogo que usa JNI (Battle Chasers, 06/12/2026)
- Sintoma: tela preta a 30 fps, `EntryPointNotFoundException ... 'Platform_initFramework' in 'CoreFrameworkNative'`.
- `DTR_LOAD_LIBS=libX.so` faz a lib virar módulo do loader; se ela guarda a JavaVM no `JNI_OnLoad` (SIGSEGV em
  `jniGetEnv`/`_JavaVM::GetEnv` com x0=0), some também `DTR_JNI_ONLOAD=libX.so`. Com as duas, o framework HandyGames iniciou.
- Asset pack guardado pelo repack como zip dentro do APK (`assets/cr.txt` → `files/assetpacks/<pack>/<v>/<v>/assets/`):
  o `setup.py` do Battle Chasers achata para `assets/` do APK mesclado.
