# Loader de .so Android arm64 (NativeActivity) em glibc: armadilhas de ABI

- Escopo: `.so` Android arm64 com `android_native_app_glue` embutido, carregada à mão num processo glibc (dArkOS
  Debian 13, glibc 2.41, RK3562). Visto no Rush Rally Origins (nov/2026). Código: `<ports>/rush-rally-origins/src`
  (`elf_loader.c`, `bionic.c`, `ndk.c`, `jni.c`) — reaproveitável para outro APK nativo.
- Esqueleto `nextos_ports_android` (new-port.sh) **não serve sem revisão**: só 2 PT_LOAD, sem ABS64 externo,
  `pthread_*_fake` inexistentes, `android_app` sem `contentRect`, tabela JNI com índices errados, sem AAssetManager.

## Armadilhas confirmadas
1. **SIGBUS em mutex**: `pthread_mutex_t`/`cond`/`rwlock`/`sem_t` do bionic são `int32[]` (alinhamento 4). Guardar ponteiro
   de 8 bytes com atômico ou usar o objeto glibc no lugar quebra. Solução: 1º int32 = 0x10000 + índice numa tabela de
   objetos glibc; valores < 0x10000 são inicializadores estáticos (mutex: 0, RECURSIVE 0x4000, ERRORCHECK 0x8000).
2. Tamanhos diferentes: mutex 40×48, attr 56×64, sem 16×32 → wrappers; `sigaction` LP64 bionic tem `sa_flags` primeiro;
   `sysconf` usa outras constantes (`_SC_PAGESIZE` 0x27, `_SC_NPROCESSORS_ONLN` 0x61); `strerror_r` é XSI
   (`__xpg_strerror_r`); `__sF`/`stdin`/`stdout`/`stderr` precisam de tradução; `getaddrinfo` devolve códigos bionic.
3. `dl_iterate_phdr` precisa incluir a .so carregada à mão, senão exceções C++ dela não acham `.eh_frame`.
4. Símbolo **definido** na .so nunca deve ser trocado por `dlsym` (a libc++ dela não é a libstdc++ do sistema).
5. Link: `-Wl,--no-as-needed -lGLESv2 -lz`, porque os símbolos GL são resolvidos na relocação, antes do SDL subir.
6. Fortify: `realpath` exige buffer `PATH_MAX` (senão "buffer overflow detected" antes de tudo).
7. EGL: jogo pode testar `EGL_RENDERABLE_TYPE & EGL_OPENGL_ES2_BIT` em `eglGetConfigAttrib` e **não criar contexto**
   se vier 0 → tela preta com `SwapBuffers` "sem GL". Devolva 4.
8. Ciclo de vida: chame o `ANativeActivity_onCreate` da própria .so e depois onStart/onResume/onNativeWindowCreated/
   onInputQueueCreated/onWindowFocusChanged; exige ALooper real (`addFd` + `pollOnce` com poll em fds).
9. Controle pode depender do lado Java (ex.: `RuInputGamepad.AssignUnusedDevice/GetDeviceExists`): sem isso o jogo
   ignora as teclas (`handled=0`). Logar toda chamada JNI desconhecida mostra o que falta.

10. **`EGL_MIN/MAX_SWAP_INTERVAL` = 0 trava o jogo** (01/12/2026, R36S): o motor monta a lista de fps como
    `taxa/intervalo` para cada intervalo entre MIN e MAX; com 0 e 0 a lista vira `{0}`, `1/0 = inf` vai para o limitador de
    quadro e a thread principal gira para sempre (estado R, `sched_yield`/`clock_gettime`, render parado, tela preta
    "ao entrar na corrida"). Responda MIN=1, MAX=2 (ou o que o Android reportaria) no `eglGetConfigAttrib`.
11. **Teclado virtual** (`OpenUpSimpleTextInput` e parecidos): o jogo fica modal esperando o Java. Responda depois, na
    thread do looper, chamando o `Java_..._onTextInputCancelled/Recieved` exportado pela própria .so.
12. **Caminho relativo**: o jogo pode gravar saves no diretório corrente, ignorando `internalDataPath` → `chdir(savedir)`.
13. **OpenSL ES bombeado no looper picota o som**: se os callbacks da fila só rodam no `ALooper_pollOnce`, o intervalo vira o
    tempo de quadro (200–1000 ms em cargas) e o buffer esvazia. Faça como o Android: thread própria chamando os callbacks
    a cada ~5 ms, trava curta só nas estruturas (nunca segura durante código do jogo), Destroy espera callback em curso.
    Rush Rally: faltas 10–16/5 s → 0. Também confira o ganho do mixer herdado (o shim do NextOS atenuava ~24 dB).
14. **Abertura lenta por shaders**: o Android dá ao driver um cache de blobs; sem ele tudo recompila. Ver
    [mali-cache-shaders-blob.md](mali-cache-shaders-blob.md).
15. **`__stack_chk_fail` falso em .so arm64** (03/12/2026, Wonder Boy): o Bionic arm64 lê o canário de `tpidr_el0+40`
    (slot TLS 5), não do `__stack_chk_guard`. No glibc, tp+16 em diante é TLS estático, e uma lib (Mali/SDL) pode gravar em tp+40
    no meio da função (ex.: `SDL_GL_CreateContext`). Correção: no executável do loader, `__thread uintptr_t r[8] __attribute__((aligned(16)))`
    no primeiro objeto, e conferir com `readelf -sW` que ele fica no offset 0 do PT_TLS (cobre tp+16..80). Diagnóstico: o disassembly mostra `mrs xN, tpidr_el0; ldr x8,[xN,#40]`.
    O loader do Rush Rally não tinha essa correção (aplicada em 08/12/2026 com os itens 16 e 18, RR igual no R36S) e quebrou no RG2 (`last_context` do `egl_shim` caía em tp+40, gravado no
    `MakeCurrent` → "stack smashing detected"). Prefira um bloco **inicializado** (`.tdata` vem antes do `.tbss`, então fica no
    offset 0 sem depender da ordem de link): `main.c` de `<ports>/recklessgetaway2/src`.
16. **Mais de um PT_LOAD executável** (RG2, 08/12/2026): o loader do RR só protegia o último PF_X como R+X; o resto do código
    ficava RW → SIGSEGV com endereço = pc na primeira função chamada. Proteja todos os PF_X (`elf_loader.c` do RG2).
    Um PF_X extra pequeno com `DT_INIT` é sinal de PairIP nativo: ver [protecao-e-licenca.md](protecao-e-licenca.md).
17. **`libc++_shared.so` do NDK** (DT_NEEDED): carregue-a como 2.º módulo antes do jogo e resolva os imports C++ dele
    (`std::__ndk1`, `__cxa_*`, `__gxx_personality_v0`, `__emutls_get_address`) nela, exceto `__cxa_atexit`/`__cxa_finalize`
    (libc). `dl_iterate_phdr` tem de listar os dois módulos (o desenrolador de exceções acha o `.eh_frame` por ali).
18. **SDL troca o tratador de SIGSEGV**: depois do `SDL_Init`/janela, o pc da falha some (aparece `raise` da libc). Reinstale o
    tratador do loader logo após criar a janela; use `dladdr` para nomear quadros fora das `.so` carregadas.
19. **Libs de terceiros só de analytics** (Miniclip `libmc*`): stubs com o nome mutilado via `__asm__("_ZN2mc…")` + `-rdynamic`;
    `std::string` do NDK devolvida por valor = struct de 24 bytes (sret em x8); string curta: byte0 = tamanho<<1. `mcstub.c` do RG2.

## Diagnóstico de travamento sem crash
`/proc/<pid>/task/*/{comm,stat,wchan}` + `gdb -p <pid> -batch -ex 'thread apply all bt'`: thread em **R** dentro da .so
= laço ativo (não deadlock); converta PC−base em símbolo com `nm -D` (a .so exporta quase tudo) e leia os campos com
`x/8fw $x19+N`. No Rush Rally: `scripts/addr2sym.py`, `scripts/disfunc.sh`.

## Teste discriminante
**Textura de substituição rosa ou fase preta com OBB disponível (Wonder Boy, RG43H):** compare a árvore extraída com o OBB montado em modo somente leitura. A presença de `shaders/` não comprova que a extração contém os atlas e demais recursos. Se o OBB original está disponível e o motor aceita sua árvore diretamente, priorize a montagem e valide na fase que falhava. Evidência em `<ports>/wonderboy/experiments/2026-12-03-video-obb.md`.

Log por fase (`[loader]` imports sem resolução, construtores, onCreate, EGL rastreado, `tecla N -> tratada=X`) + kmsgrab
(RK3562) ou captura própria por `glReadPixels` no `eglSwapBuffers` sob pedido (R36S, onde kmsgrab não funciona).
- **FMOD Ex antigo (4.44) em guest ARMv7 sobre kernel AArch64 recusa com `FMOD_ERR_NEEDSHARDWARE`** antes de abrir o áudio: ele procura `vfp`/`neon`
  no `/proc/cpuinfo`, e o kernel AArch64 escreve `fp`/`asimd`. Correção da NextOS no Titan Souls: na leitura de `/proc/cpuinfo` pelo guest, acrescentar
  `vfp vfpv3 vfpv3d16 neon` só quando `fp`/`asimd` existem (regra do jogo, não global). Fonte: github.com/NextOs-Ports/titansouls-nextos (GPL-3.0,
  adaptador do port; o framework não é publicado), README de 01/12/2026. Outra lição de lá: Mali-400/450 (Utgard) faz o fragment em FP16 — coordenada
  numa atlas de 1024 px pode arredondar para o tile vizinho (grade de 1 px).

