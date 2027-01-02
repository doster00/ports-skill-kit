# Triage de .exe Windows D3D9 para port (caso CMOF)

## Sintoma
Bruno manda um .exe solto perguntando decompilação/port. Ex.: `CMOF_0_fdhp.exe`
= Castlevania: Lords of Shadow – Mirror of Fate HD (MercurySteam, Steam 282530).

## Causa / diagnóstico rápido (estático, sem executar)
- VersionInfo + PDB path identificam jogo/engine na hora; imports dizem o resto:
  `d3d9.dll`+`d3dx9_43.dll` (só D3DXGetShaderConstantTable), `fmodex.dll`,
  `steam_api.dll`, `DINPUT8`+`XINPUT1_3`, `MSVCR100` = C++ nativo MSVC2010, sem packer.
- RTTI íntegro (1.135 classes) e strings de paths (`packs/*.pkg`, `system/files.toc`,
  `gui/scripts/*.lua`) revelam formato de assets e Lua 5.1 sem abrir o jogo.
- AppID Steam é a constante do `SteamAPI_RestartAppIfNecessary` (xref no Rizin);
  `-safemode` no main força 640x480 — útil em teste Wine.
- .data gigante com entropia ~0.07 = globais/BSS, não asset embutido: exe sozinho
  não roda, faltam packs+DLLs (~2 GB).

## Correção / decisão
- D3D9 i386 não vai de box64 (x86_64): pede box86+Wine32; WineD3D em Mali sem
  Vulkan é o gargalo. R36S inviável, RG52 só experimento.
- Recomp estática de engine própria C++ (7k funções, D3D9/FMOD/Steam/Lua) é
  projeto de meses. Sem versão Switch/Android/Linux, não há rota NVN/pmunity.
- Veredito honesto cedo economiza semanas: decompilar p/ entender ≠ port jogável.

## Como detectar em outro port
1. `file`+VersionInfo+PDB; 2. imports (D3D9 vs D3D11 vs GL vs SDL); 3. RTTI/strings
   de asset; 4. existe build Linux/Android/Switch do mesmo jogo? Se só Windows
   D3D9 i386, classificar como experimento Wine no RG52 ou descartar p/ R36S.
