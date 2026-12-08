# GameMaker: distinguir VM de YYC antes de começar

- Escopo: gmloader-next em dArkOS, jogos GOG/Steam/APK, nov/2026 (Crypt Custodian, Berserk Boy, Skelethrone, Swords of Ditto, Well Dweller).
- Teste: liste os chunks do `data.win`. Com **CODE/VARI/FUNC** = VM (bytecode) → gmloader-next serve, use o runtime/libyoyo de
  um port PortMaster da mesma versão (ex.: Deltarune para runtime 2022.11–2023.1). **Sem** esses chunks = YYC: a lógica está
  compilada no `.exe` x86-64 → sem rota (pesquisados sem sucesso: gm-recomp, kwik-yyc, yyc-toolbox, Butterscotch).
  `options.ini` com `[LLVM-WINDOWS]` também indica YYC.
- Exceção: YYC de Switch/Android que vem com loader próprio (Well Dweller: `libwelldweller_game.so` + NsoLoader) → loader sobre gmloader-next.
- Memória: o runner lê o `game.droid` inteiro. Swords of Ditto (912 MB) não coube no R36S mesmo reduzido a 615 MB
  (texturas pela metade, áudio 22 kHz mono). zram rende pouco com PNG/WAV. Meça o pico antes de prometer 1 GB.
- Texturas externas `.yytex` (QOI) carregam por grupo: dá para reduzir se a RAM estourar.
