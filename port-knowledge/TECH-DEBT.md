# Technical debt

Things we know need doing, but not now. Each item: date, context, what to do, definition of done.

## 1. Centralized native Android loader (2026-12-08)
- **Problem:** every NativeActivity APK port has its own copy of the loader (`elf_loader.c`, `bionic.c`, `ndk.c`, `jni.c`,
  EGL/OpenSL shims) and fixes do not propagate. Known copies: `ports/rush-rally-origins/src`,
  `ports/wonderboy/src`, `ports/recklessgetaway2/src` (the most complete). Hades probably has another; check.
  Example of the cost: the `tpidr_el0+40` canary was fixed in Wonder Boy and broke again in RG2; Rush Rally
  still lacks that fix and the one for the multiple PF_X segments.
- **To do:**
  1. Survey **all** ports in `D:/Projetos/ports` that have their own loader (search for `elf_loader.c`, `so_loader.c`,
     `so_util`, manual `dlopen`, `android_main`, `ANativeActivity_onCreate`) and note the origin, features and fixes of each.
  2. Common core in `tools/androidloader/` (multi-module ELF with DT_INIT, bionic→glibc,
     NDK, generic JNI, EGL GLES2/3, OpenSL/SDL, shader cache, capture, crash handler, native PairIP detector,
     parameterized `build/cycle/run-test` scripts). Per game, only a `game.c` (libs, JNI answers, stubs, hooks) and the launcher.
  3. Migrate Rush Rally first (the reference that works on the R36S) and validate menus/race/sound by capture; then
     Wonder Boy (RG43H); then the rest of the survey.
  4. README + an entry in `entries/` + a mention in the `/ports` skill.
- **Done when:** RR and Wonder Boy run on the core with no regression (capture + sound), and the survey is in this section.
- **Model:** survey and migration = Sonnet/Codex; designing the core/`game.c` boundary = Opus.
- **Meanwhile:** when copying a loader, apply items 15–19 of `entries/loader-so-android-bionic-glibc.md`.

## 2. Hub root with loose scripts (2026-12-08)
- `<kit>` has dozens of `gow-*`, `rdr-*`, `hades-*`, `*-undermine*.tmp.py`, logs and `.bmp` files from old sessions.
- **To do:** move each one to the corresponding port's folder (or `archives/`) and check that `ESTRUTURA.md` is still accurate.

## portgen: outdated dtr-loader template adapter (2026-12-15)
- `extras/portgen/templates` generates an old `libdtr-adapter.so` (sha ece5831b); the fixed one (objfix, cursor) is in `ports/strangerthings1984/experiments/adapter-mid/`. Update the template and the `launch.sh` cursor line (see `ports/deathsdoor/STATUS.md`).
