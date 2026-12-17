# SDK Netflix NGP "novo" (namespace `Netflix.Games`) em jogo Unity IL2CPP (Death's Door, 15/12/2026)

Jogos Netflix recentes usam o **NGP SDK novo** (`Netflix.Games.*`), diferente do antigo `com.netflix.unity.api.NfUnitySdk`
exposto como `NfUnitySdk`/`NetflixEventSenderImpl` (Stranger Things 1984, ver [strangerthings1984]). No `dtr-loader` o stub
do SDK antigo **não acha as classes** (`[dtr/netflix] NetflixEventSenderImpl=(nil)`), e a tela fica preta.

## Arquitetura (confirmada por dump IL2CPP + objdump)
- `NetflixPluginManager` (sem namespace, código do jogo): `Init()`, `isInitialized`, `hasProfile`, `InitializedAndReady()`.
- `SdkProvider` (`Netflix.Games`): `GetSdk()` devolve o campo `_platformSdkImpl` (`IPlatformSdk`); `InitializeSdkImpl()`
  cria o SDK (só o ctor — **não** toca JNI).
- `AndroidSdk : PlatformSdk` (`Netflix.Games`): implementação real. Os overrides (`SetupCrashReporter`, os 10 `Create*Api`,
  `GetNativeSdkVersion`, `PublishToEventSink`, `GetTestParams`, `doTestLogin`) passam por `get_nfgSdk()`, que lê o objeto Java
  `com.netflix.unity.api.NfUnitySdk` e o campo `UnityPlayerActivity.mUnityPlayer` — **ausente neste loader** → exceção
  "Field mUnityPlayer ... not found" / SIGILL dentro de `NetflixPluginManager.Init` → **tela preta**.
- **A classe base `PlatformSdk` já é o "dummy"**: seus `Create*Api()` (virtuais) devolvem os `NoOp*Api` (NoOpAccessApi,
  NoOpCrashReportingApi, NoOpProfilesApi, …) e `SetupCrashReporter()` não usa JNI. Confira por objdump: só o `AndroidSdk`
  chama `get_nfgSdk` (procure o `bl` para a RVA de `get_nfgSdk` nos corpos; os métodos da base não têm).

## Correção pelo adaptador (sem alterar o APK)
Fazer a instância `AndroidSdk` se comportar como a base NoOp: reescrever o início de cada override do `AndroidSdk` com um
salto (`write_jump`, `ldr x16;br x16;.quad`) para o método homônimo da base `PlatformSdk` (ponteiro nativo = `*(void**)MethodInfo`,
obtido por `il2cpp_class_get_method_from_name`). Aplicar cedo (a cada tick do IL2CPP até `il2cpp_class_from_name` achar as
classes), **antes** de `NetflixPluginManager.Init`. Em Death's Door: `il_nf_sdk_dummy()` no `dtr-adapter.c`, ligado por padrão
(`DTR_NF_SDK_DUMMY=0` desliga). Resultado: roda sem crash (frame 1500, versão do jogo logada, `NetflixDeepLinkHandler awake`).

Não contorna licença: sem SDK Netflix instalado não há conta a verificar; o dummy só evita a leitura de um campo Java ausente
(mesma decisão de "Netflix = aviso", distribuímos só a estrutura).

## Armadilha: `write_jump` (16 bytes) em método curto vizinho
Um salto absoluto ocupa **16 bytes**. `AndroidSdk.IsAccessFeatureSupported` é um stub de **8 bytes** (`mov w0,#x; ret`) colado
logo antes de `SetupCrashReporter`; o salto transbordava e sobrescrevia o início do vizinho → `SIGILL (ILL_ILLOPC)` no começo
de `SetupCrashReporter` (o `*pc` era o `.quad` de outro alvo). **Guarda:** antes de gravar o salto, procurar `ret` (`0xd65f03c0`)
nas 4 primeiras instruções do método; se houver, é stub curto — **não redirecionar** (stub curto não chama `get_nfgSdk`, é
inofensivo). Vale para qualquer patch por salto de 16 bytes em código IL2CPP, não só Netflix. (O `DTR_NOOP` genérico grava só
4 bytes `ret` e não tem esse risco.)

## Bloqueio seguinte: Wwise `CSharp_WakeupFromSuspend` derruba a cena de boot (Death's Door, 16/12/2026)
Passado o SDK Netflix, a cena de boot (`SetupScene.Start`) chama `AkSoundEnginePINVOKE.CSharp_WakeupFromSuspend` (Wwise). Sem
`libAkSoundEngine.so` carregada como módulo do loader, o P/Invoke lança `EntryPointNotFoundException` dentro da corrotina →
boot morre → preto (mesmo padrão do DREDGE/Firebase). Carregar a lib (`DTR_LOAD_LIBS=libAkSoundEngine.so` +
`DTR_JNI_ONLOAD=libAkSoundEngine.so`, pois tem `JNI_OnLoad`) resolve os entry points e o boot **completa** até "Loading title
screen" + menu. Mas sem `libOpenSLES` no aparelho a init nativa do Wwise (`AkInitializer.Awake` → "Setting Plugin DLL path to:
NULL") chama símbolo nulo → **SIGSEGV** (`relocate ... N sem resolver`). Opções p/ título estável: `DTR_NOOP` na init do Wwise
(`AkInitializer::Awake`) mantendo a lib carregada; ou stub para os símbolos sem resolver. Áudio Wwise real exige resolver OpenSLES.

## Render preto no título mesmo com o boot completo: variantes de shader ausentes
Netflix stripa o shader blob p/ a plataforma do build. No loader aparece `Desired shader compiler platform 5 is not available in
shader blob` (muitas vezes) e `RenderingCommandBuffer: shader Hidden/PostProcessing/Bloom: invalid pass index` → a stack de
pós-processamento (Bloom/HBAO/Chromatic) e variantes podem não desenhar → tela preta mesmo com a UI ativa. Investigar render
(desligar pós-processamento, forçar variante de shader) é fase à parte.

## Diagnóstico de imagem com o display ocupado
Se outro jogo/port segura o `/dev/dri/card0`, o `dtr-loader` enche o log de `Could not queue pageflip: -16` (EBUSY), a sonda
`gl: frame proof` lê `0% non-black` e o `kmsgrab` captura a tela do OUTRO jogo. Confirme com `sudo fuser -v /dev/dri/card0`
antes de culpar o render do jogo. (Não matar o outro jogo sem a palavra do usuário.)
