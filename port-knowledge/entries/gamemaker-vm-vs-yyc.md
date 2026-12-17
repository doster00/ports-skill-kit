# GameMaker: tell VM from YYC before starting

- Scope: gmloader-next on dArkOS, GOG/Steam/APK games, Nov 2026 (Crypt Custodian, Berserk Boy, Skelethrone, Swords of Ditto, Well Dweller).
- Test: list the chunks of `data.win`. With **CODE/VARI/FUNC** = VM (bytecode) → gmloader-next works, use the runtime/libyoyo of
  a PortMaster port of the same version (e.g. Deltarune for runtime 2022.11–2023.1). **Without** those chunks = YYC: the logic is
  compiled into the x86-64 `.exe` → no route (searched without success: gm-recomp, kwik-yyc, yyc-toolbox, Butterscotch).
  `options.ini` with `[LLVM-WINDOWS]` also indicates YYC.
- Exception: Switch/Android YYC that ships with its own loader (Well Dweller: `libwelldweller_game.so` + NsoLoader) → loader on top of gmloader-next.
- Memory: the runner reads the whole `game.droid`. Swords of Ditto (912 MB) did not fit on the R36S even reduced to 615 MB
  (textures halved, audio 22 kHz mono). zram gives little with PNG/WAV. Measure the peak before promising 1 GB.
- External `.yytex` textures (QOI) load per group: they can be reduced if RAM runs out.
