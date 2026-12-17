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

## Unity 2022.3 com portão Crunchyroll e lib de mod (Metal Slug Tactics, 16/12/2026)
- FMOD em APK 2022.3 carrega sozinho pelo adaptador (`nx_load(libfmod.so)`, `AudioDevice do FMOD -> SDL`): **não** precisa de preload.
- `DTR_LOAD_LIBS` e `DTR_JNI_ONLOAD` separam por **vírgula** (`a.so,b.so`); com espaço vira um nome só ("ausente").
- `DTR_NOOP` sem namespace não acha classe que tem namespace e não avisa: use `Ns.Classe::Metodo:n` (ex.: `CRArcadeDemo.IAPManager::InitializePurchasing:0`).
  Ele é aplicado na troca de quadro; serve para `Awake` de cena carregada depois dos primeiros quadros.
- Exceção no `Awake` (aqui o `GoogleBillingClient` nulo) corta o resto do `Awake` e o jogo fica parado no splash sem erro visível.
  Alternativa a testar: `ST_NONNULL_OBJECT_FALLBACK=1` (DREDGE).
- `/proc/self/maps` com este loader: antes da imagem carregada de cada `.so` há uma visão `r--p 00000000` do arquivo inteiro.
  Quem pega a 1.ª linha como base (menus de mod com And64InlineHook) engancha a cópia errada. O adaptador do Metal Slug Tactics
  filtra isso com `DTR_MAPS_FILTER=1` (`ports/metal slug tactics/portgen/.../adapter/dtr-adapter.c`, `fopen`). Neste jogo não resolveu o splash.
- Il2CppDumper 6.7.46 (net7) roda com .NET 11 usando `DOTNET_ROLL_FORWARD=Major`; aceita metadata v31 (2022.3).
- Script de teste por SSH com captura e saída limpa: `ports/metal slug tactics/scripts/msttest.sh`. O processo do jogo é
  `ld-linux-aarch64.so.1 ... unity6-gles3`, não `dtr-loader`: matar pelo nome errado deixa o jogo vivo e o ES sobe preto (pageflip -16).
