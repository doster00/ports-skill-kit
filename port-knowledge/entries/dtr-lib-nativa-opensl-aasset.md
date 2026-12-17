# dtr-loader: lib nativa extra do jogo (Wwise etc.) com OpenSL ES e AAssetManager

**Sintoma:** lib carregada por `DTR_LOAD_LIBS` (ex.: `libAkSoundEngine.so`) fica com N relocações sem resolver e dá SIGSEGV em
endereço 0 na primeira chamada nativa (Wwise: `AkInitializer.Awake` logo após "Setting Plugin DLL path to: NULL").

**Causa:** o dtr-loader não fornece `libOpenSLES` nem `AAsset*` (libandroid). Imports ligados por DT_NEEDED são resolvidos na
relocação: precisam existir como módulo do loader **antes** do `nx_relocate` da lib.

**Correção (Death's Door, 16/12/2026):** no `load_extra` do adaptador, antes do bloco `DTR_LOAD_LIBS`:
- `load_sles()` — módulo-stub `libOpenSLES.so` + shim glibc OpenSL→SDL2 (pmunity, MIT, wild1walker). Fonte: `<ports>/strangerthings1984/experiments/sles/`.
- `load_aasset()` — módulo-stub `libandroid.so` com os 8 `AAsset*` + funções no adaptador que abrem `<pasta>/assets/<nome>`.
  Fonte: `<ports>/deathsdoor/experiments/adapter/` (`dtr-adapter.c`, `aasset/stub.c`).
- Técnica comum: `nx_load(stub, "<nome>.so")` + `nx_relocate` + `override_symbol` por nome.
- Liste os imports da lib com pyelftools (`SHN_UNDEF`) para saber quais faltam.

**Construtores estáticos (16/12/2026, resolvido):** `nx_load` + `nx_relocate` NÃO rodam o `INIT_ARRAY` da lib. O loader exporta
`void nx_run_init(void *mod)` (idempotente); chame-o depois do `nx_relocate` (no adaptador: `DTR_NO_RUN_INIT=1` desliga).
Sem isso, globais com construtor ficam zerados. No Wwise o `CAkBankList::m_BankListLock` (CAkLock, pede mutex RECURSIVO)
virou mutex NORMAL criado preguiçosamente pelo `slot()` do loader, e a thread de bancos travou em si mesma logo após
"Sound engine initialized" (`gdb`: dono do futex = a própria LWP, `kind`=512 → tipo normal).
- Diagnóstico de impasse por gdb python: `<ports>/deathsdoor/scripts/dd-hang.sh` + `dd-hang.gdb` (cadeia por x29,
  palavras do mutex com dono/kind) + `dd-got.gdb` (para onde aponta o GOT de cada import).

# dtr-loader: EGL emulado só anuncia ES2 → Unity cria dispositivo GLES2

**Sintoma:** jogo Unity (2021) roda, quadros andam, mas a tela fica PRETA. Log: `Desired shader compiler platform 5 is not
available in shader blob` (5 = GLES20) e `Invalid pass number (1) for Graphics.Blit` a cada quadro; GL_VERSION diz ES 3.2.

**Causa:** no caminho SDL do dtr-loader, `eglGetConfigAttrib(EGL_RENDERABLE_TYPE)` devolve 4 (só ES2_BIT) e
`eglQueryContext(EGL_CONTEXT_CLIENT_VERSION)` devolve 2. O contexto real do Mali é ES 3.2, mas o Unity acredita no EGL e escolhe
GLES2; jogo exportado só com GLES3 fica sem shaders (fallback de erro).

**Correção (Death's Door):** `egl_es3()` no adaptador troca em memória as duas constantes (`0x2315c`: `mov w1,#4`→`#0x44`;
`0x23860`: `mov w1,#2`→`#3`) só se os bytes conferirem (dtr-loader sha256 `ca09a645…`); `DTR_NO_EGL_ES3=1` desliga.
Fonte: `<ports>/deathsdoor/experiments/adapter/dtr-adapter.c`. Base do loader = `&nx_load - 0x34968` nessa build.
Resultado: tela de título por kmsgrab no RG43H. Vale para qualquer Unity do dtr-loader com "platform 5" no log.

## Wwise sem som no dtr-loader: dlopen("libaaudio.so") "dá certo" (Death's Door, 16/12/2026)
Sintoma: Wwise inicializa, mas loga `Hardware audio subsystem stopped responding. Silent mode is enabled.` e nenhuma chamada OpenSL chega ao shim.
Causa: o loader responde `dlopen(libaaudio.so) -> global scope`; o Wwise (2019.2+) escolhe AAudio e o `dlsym(AAudio_createStreamBuilder)` dá NULL.
Correção: módulo-stub `libaaudio.so` + `override_symbol` com AAudio→SDL2 (`ports/deathsdoor/experiments/adapter/dtr-adapter.c`, `load_aaudio`;
stub em `experiments/adapter/aaudio/`). Serve também para Unity 6000.5 (FMOD por AAudio). Ver com `DTR_VERBOSE=1`: `dlopen(libaaudio.so)`.
