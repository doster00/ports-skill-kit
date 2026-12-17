# IL2CPP sem log: achar onde o jogo para com `perf probe` (uprobes) e o dump

- Escopo observado: RG43H Pro, dArkOS rg43h 1.13 (`perf` e `gdb` instalados), pmunity rota `apk`, DREDGE (Unity 2021.3
  IL2CPP arm64), 02/12/2026. Vale para qualquer jogo IL2CPP carregado de arquivo (`libil2cpp.so` mapeado do cartão).

## Quando usar
Build de release não registra nada (`Debug.Log` removido) e o jogo fica num estado parado (carregamento infinito,
menu que não reage) mas continua desenhando. `perf record` por amostragem não mostra quem **espera** (sem CPU).

## Como
1. Dump: Il2CppDumper (`DOTNET_ROLL_FORWARD=Major dotnet Il2CppDumper.dll libil2cpp.so global-metadata.dat out`).
   Cópia guardada: `tools/recomp/il2cppdumper/` (v6.7.46, net7; rode com `< /dev/null`, senão trava no "Press any key").
   **Não lê metadata v39 (Unity 6000.3)**: "not a supported version[39]" (Minishoot, 09/12/2026). Sem dumper, os nomes de
   classes/métodos ainda saem das strings do `global-metadata.dat` (regex em Python).
   `script.json` → mapa RVA → nome (`ScriptMethod[].Address/Name`).
2. No aparelho: `sudo perf probe -x /roms/ports/<p>/lib/libil2cpp.so -a 0x<RVA>` (o RVA serve como offset do arquivo;
   confirmar com uma probe num método sabidamente quente, ex. `InControl.PlayerAction$$UpdateBindings`).
3. Contar: `sudo perf stat -e 'probe_libil2cpp:*' -p <pid> -- sleep 4`. Zero em todos os `MoveNext` do jogo e em
   `UnityEngine.WaitUntil$$get_keepWaiting` = ninguém está verificando nada: espera por callback/Task que não volta.
4. Sequência: probes em todos os métodos das classes do caminho (TitleController, SaveManager, SceneLoader…) + todos os
   `MoveNext` do jogo; `perf record -e 'probe_libil2cpp:*' -p <pid>`; `perf script -F time,event` e mapear de volta.
   O último método antes do silêncio mostra onde parou.
5. Argumentos: `nome=0x<RVA> m0=+20(%x1):x64 m1=+28(%x1):x64 …` lê o começo de uma `System.String` (UTF-16 a partir de
   +0x14) passada em x1 (x0 em estático, x2 no 2º argumento de instância). Nos construtores de `System.Exception` dá a
   mensagem de cada exceção, com `-g --call-graph fp` a pilha (base = endereço da probe − RVA).

## Cuidados
- 540 probes deixam o jogo visivelmente lento; 14–42 não.
- Sempre `sudo perf probe -d 'probe_libil2cpp:*'` no fim; um script morto no meio deixa as probes instaladas.
- `perf record` só grava em disco no fim; para espiar, encerre o processo-alvo (`-p` termina junto).
- Desmontagem: `llvm-objdump -d --start-address --stop-address` no WSL + nomes dos `bl` pelo `script.json`.

## Fonte
`<ports>/dredge/STATUS.md` ("Ferramentas desta investigação"), scripts `scripts/rec2.sh`, `rec3.sh`, `up6.sh`.
