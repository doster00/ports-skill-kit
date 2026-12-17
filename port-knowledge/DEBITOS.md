# Débitos técnicos

Coisas que sabemos que precisam ser feitas, mas não agora. Cada item: data, contexto, o que fazer, critério de pronto.

## 1. Loader Android nativo centralizado (08/12/2026)
- **Problema:** cada port de APK NativeActivity tem a sua cópia do loader (`elf_loader.c`, `bionic.c`, `ndk.c`, `jni.c`,
  shims EGL/OpenSL) e as correções não se propagam. Cópias conhecidas: `ports/rush-rally-origins/src`,
  `ports/wonderboy/src`, `ports/recklessgetaway2/src` (a mais completa). Hades provavelmente tem outro — conferir.
  Exemplo do custo: o canário `tpidr_el0+40` foi corrigido no Wonder Boy e quebrou de novo no RG2; o Rush Rally
  ainda não tem essa correção nem a dos vários PF_X.
- **Fazer:**
  1. Levantar **todos** os ports em `D:/Projetos/ports` com loader próprio (procurar `elf_loader.c`, `so_loader.c`,
     `so_util`, `dlopen` manual, `android_main`, `ANativeActivity_onCreate`) e anotar origem, recursos e correções de cada um.
  2. Núcleo comum em `tools/androidloader/` (ELF com vários módulos + DT_INIT, bionic→glibc,
     NDK, JNI genérico, EGL GLES2/3, OpenSL/SDL, cache de shaders, captura, tratador de falhas, detector de PairIP nativo,
     scripts `build/cycle/run-test` parametrizados). Por jogo só um `game.c` (libs, respostas JNI, stubs, ganchos) e o launcher.
  3. Migrar o Rush Rally primeiro (referência que funciona no R36S) e validar por captura menus/corrida/som; depois
     Wonder Boy (RG43H); depois os demais do levantamento.
  4. README + entrada em `entries/` + citação na skill `/ports`.
- **Pronto quando:** RR e Wonder Boy rodam com o núcleo sem regressão (captura + som), e o levantamento está nesta seção.
- **Modelo:** levantamento e migração = Sonnet/Codex; desenho da fronteira núcleo/`game.c` = Opus.
- **Enquanto isso:** ao copiar um loader, aplique os itens 15–19 de `entries/loader-so-android-bionic-glibc.md`.

## 2. Raiz do hub com scripts soltos (08/12/2026)
- `<kit>` tem dezenas de `gow-*`, `rdr-*`, `hades-*`, `*-undermine*.tmp.py`, logs e `.bmp` de sessões antigas.
- **Fazer:** mover cada um para a pasta do port correspondente (ou `archives/`) e conferir se `ESTRUTURA.md` continua certo.

## portgen: adaptador do template dtr-loader desatualizado (15/12/2026)
- `ferramentas/portgen/templates` gera `libdtr-adapter.so` antigo (sha ece5831b); o corrigido (objfix, stub Netflix NfUnitySdk, cursor) está em `ports/strangerthings1984/experiments/adapter-mid/`. Atualizar o template e a linha do cursor do `launch.sh` (ver `ports/deathsdoor/STATUS.md`).
