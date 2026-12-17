# Loader dtr/unity6-gles3: splash de serviço (Crunchyroll) e FMOD sem construtores

Origem: Metal Slug Tactics (APK Crunchyroll Games, Unity 2022.3 IL2CPP), RG43H, 16/12/2026. Detalhes em
`<ports>/metal slug tactics/STATUS.md`.

## Splash de serviço parado (Crunchyroll Games e afins)
- Sintoma: splash congelado, `NullReferenceException` em `LoadingView.PopulateWithError` vindo de `Controller.<DisplaySplashScreen>`.
- Não era rede (o console tinha internet). O `MoveNext` testa `UniWebViewSafeBrowsing.IsSafeBrowsingSupported` (Java/Custom Tabs,
  falso na JNI falsa) e monta o erro sozinho. Com true, cai no login Java (`AndroidSilentLogin.GetRefreshToken`).
- Correção sem tocar no APK (adaptador `dtr-adapter.c` do portgen):
  - `DTR_NOOP=UniWebViewSafeBrowsing::get_IsSafeBrowsingSupported:0=1` — `:n=V` faz o método devolver V (`mov w0,#V; ret`).
  - `DTR_REDIRECT=CRArcadeDemo.Controller::LoadPrevCachedData:0>CRArcadeDemo.Controller::ProceedToGame:0` — o início do 1.º
    método vira salto para o 2.º (mesma assinatura). `InitUserCache` cria o cache e termina em `LoadPrevCachedData` → vai ao jogo.
- Como achar o ponto: Il2CppDumper (`DOTNET_ROLL_FORWARD=Major`), desmontar o `MoveNext` com objdump e anotar os `bl` com
  `script.json` (nome por endereço). Atenção a funções dobradas (ICF): confira o destino final.
- Lib de mod do repack (`libPDALIFE.so`: KittyMemory + And64InlineHook, strings XOR) não foi necessária.

## FMOD cai em FMOD_Memory_GetStats / FMOD_System_Create (endereço 0x38/0x70)
- Causa: `nx_load` + `nx_relocate` não rodam o `.init_array`; o construtor do libfmod 2.02 cria `gGlobal->memPool` (+432).
- O adaptador agora roda os construtores de libfmod/libfmodstudio depois de relocar (log `[dtr/init] ... N construtores`;
  desligar com `DTR_NO_FMOD_INIT=1`). Base = início − offset do mapeamento em `/proc/self/maps`; `DT_INIT_ARRAY` lido do arquivo.
- Libs de `DTR_LOAD_LIBS` continuam sem construtores (cuidado ao estender: libs de mod disparam threads de patch).

## FMOD sem som, nenhum banco carregado (FMODUnity com AndroidUseOBB)
- Sintoma: FMOD abre a saída SDL, mas nenhum `[dtr/fmod] LoadBankFile` aparece. `FMODUnity.Settings.AndroidUseOBB` true faz o
  `RuntimeManager.LoadBank` usar `loadFromWeb` (UnityWebRequest em `jar:file://…!/assets/`), que falha sem aviso.
- Correção: `DTR_PATCH=libil2cpp.so:0xRVA=14000013` troca o `cbz w8` (após `ldrb w8,[x0,#0xCB]`) por um `b` para o ramo
  `loadBankFile`; o gancho LoadBankFile do adaptador agora também redireciona `…!/assets/X` para `<port>/assets/X`.
  Ache o RVA desmontando `FMODUnity.RuntimeManager.LoadBank(string,bool,string)` (ele muda conforme o jogo).
- `DTR_PATCH=lib.so:0xRVA=HEX32[,...]`: grava uma instrução de 32 bits numa lib da pasta `lib/` (base pela /proc/self/maps).

## FMOD 2.02 novo: AudioDevice.write([SI)V (short[])
- O adaptador só reconhecia `write([BI)V`; com `([SI)V` o mixer escrevia no AudioTrack falso (mudo). Agora aceita os dois
  (`n` em amostras). A JNI falsa **não** implementa `GetShortArrayElements` (186: devolve ponteiros → ruído alto/"travado");
  usar `GetShortArrayRegion` (202) num buffer próprio. Diagnóstico: log `[dtr/audio] pico N` a cada 5 s e arquivo `audiodump`
  na pasta do port → `audio-dump.raw` (3 s, S16LE).
