# Medir um Unity IL2CPP de Windows para recompilação estática

Escopo: jogo Unity IL2CPP só de PC (GameAssembly.dll), quando se quer avaliar rota **sem emulação**
(traduzir só o código gerado para ARM, compilar a `libil2cpp` do fonte do Editor e usar a `libunity.so` Android da mesma versão).
Primeiro caso: Gestalt: Steam & Cinder (14/12/2026, `<ports>/gestalt/STATUS.md`).

## O que se aprendeu

- **O MSVC põe o código gerado numa seção PE própria chamada `il2cpp`**; `.text` fica só com runtime + CRT
  (Gestalt: 28 MB vs 2,3 MB). A fronteira "traduzir × recompilar do fonte" vem pronta.
- Todas as importações do Windows (kernel32, ws2_32, ole32, baselib.dll…) são do runtime → somem com a libil2cpp do fonte.
- O ponto de contato com o motor são as **icalls** (strings `UnityEngine.X::metodo(...)` no `.rdata`) e as exportações `il2cpp_*`.
- Build x86 de 32 bits pareia com Android **armv7** (mesmo tamanho de ponteiro → mesmo layout de objeto); x64 pareia com arm64.
- Riscos medíveis: funções com `fs:` (SEH do MSVC x86, try/catch), `jmp` indireto (tabelas de switch), x87.

## Ferramentas

- `tools/recomp/il2cppdumper/bin/Il2CppDumper.dll` foi compilado para .NET 7; com só o .NET 11 instalado rode
  `DOTNET_ROLL_FORWARD=Major dotnet Il2CppDumper.dll GameAssembly.dll global-metadata.dat SAIDA` (o erro de "ReadKey" no fim é inofensivo).
- Scripts prontos (copiar e adaptar): `<ports>/gestalt/experiments/medir_codigo.py`
  (seções, importações, icalls, desmontagem por função com capstone, KB por assembly via `dump.cs`)
  e `medir_assets.py` (UnityPy: texturas por formato e RGBA32 equivalente, shaders por plataforma, áudio).
- `python -I` esconde os pacotes do site do usuário (capstone, UnityPy) → use `python -P` com os scripts numa pasta nossa.

## Para avaliar assets

- Mali não tem BC/DXT: conte o que está em DXT/BC (só isso precisa conversão). RGBA32 serve como está, mas pesa RAM.
- Shaders só `d3d11`: separe os com fonte pública (Built-in, PostProcessing v2, TMP, UI Extensions…) — recompilam no Editor para
  GLES3 — dos de asset pago sem fonte, que exigem DXBC→GLSL ES.
- Some o `.resS` do `sharedassetsN` da cena mais cara + os residentes para estimar o pico de textura na GPU.
