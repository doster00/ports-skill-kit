# Créditos

## Deste kit

- **doster00**: skill, base de conhecimento, roteador, ferramentas em `tools/`, `apkport`, `portgen`, `forceclose`,
  `port-template`. Trabalho feito com auxílio de agentes de código (Claude Code e Codex).

| Ferramenta | Autor | Origem (port onde nasceu) |
|---|---|---|
| `tools/handheld/handheld.py` | doster00 | coleta comum (nov/2026) |
| `tools/switch/swpkg.py`, `nsz2nsp.py` | doster00 | Crypt Custodian, Aggelos, Well Dweller |
| `tools/switch/nvn_extract_src.py`, `nvn_glslc_to_gles.py` | doster00 | Torchlight II (Switch) |
| `tools/recomp/pe_triage.py`, `yyc_scan.py` | doster00 | RE1 HD, Animal Well, Berserk Boy |
| `tools/device/exitwatch.py`, `framesum.py`, `raw2png.py` | doster00 | Infinitevania/Olija, Olija, Crypt Custodian/Animal Well |
| `tools/gpu/vkmemlog` | doster00 | Chained Echoes |
| `apkport`, `portgen`, `forceclose`, `port-template` | doster00 | ver README de cada um |

## Terceiros: projetos que as ferramentas e a base usam ou estudaram

Nenhum código destes projetos vem neste kit, exceto onde indicado com a licença. Use-os a partir das fontes oficiais.

| Projeto | Autor(es) | Onde entra |
|---|---|---|
| PortMaster (launcher, `control.txt`, gptokeyb2, pugwash) | equipe PortMaster | empacotamento e controles de todos os ports |
| ArkOS / dArkOS | christianhaitian; fork RK3562 (RG52/RG43) de mamaich | firmware alvo |
| portmaster-unity (pmunity, `ua_host`) | wild1walker (original); fork de ruslan-k | rota Unity de PC e APK |
| gmloader / gmloader-next | JohnnyonFlame e colaboradores do PortMaster | rota GameMaker VM; `portgen` inclui a licença GPL-2.0 em `templates/gamemaker/game/licenses/` |
| nextos_ports_android, adaptadores 20XX/PORTLANDIA/T2, runtimes Switch | NextOS Ports (github.com/NextOs-Ports; autor "testing" e equipe), GPL-3.0 | loaders de APK e de Switch nativo; scripts dos templates do `portgen` são adaptados deles (GPL-3.0, texto em `templates/unity/game/licenses/`) |
| DroidPlay | enjoyerofslop (github.com/enjoyerofslop/droidplay-core) | Switch NVN → Vulkan |
| malisx2 | bmdhacks (github.com/bmdhacks/malisx2) | libmali alternativa do R36S |
| Aurora GLES | bmdhacks | referência para NSMBW |
| nxnative | seedds (github.com/seedds/nxnative) | referência de Switch nativo |
| animalwell-port (recompilação x86-64 → GLES) | bbbreaddd ("bread") | lição em `entries/recomp-estatica-pc-x86-64.md` |
| Bender Port Builder | autor do pacote "Bender" | estudado só por leitura (`entries/bender-port-builder.md`) |
| `port_clocks.py` (relógios do RK3326) | pacote Infernax/PvZ Fusion de terceiros, autor não identificado no arquivo | citado na base; não incluído |
| box86 / box64 | ptitSeb e colaboradores | x86 em ARM |
| Wine | projeto Wine | jogos Windows |
| Il2CppDumper | Perfare | nomes e offsets de IL2CPP |
| dxbc-spirv | doitsujin (Philip Rebohle) | shaders D3D9 SM3 |
| SPIRV-Cross, glslang | Khronos Group | SPIR-V → GLSL ES, validação |
| innoextract | Daniel Scharrer | instaladores GOG |
| nxdumptool, Lockpick_RCM | DarkMatterCore; shchmue | dump do próprio Switch do usuário |
| SDL2/SDL3 | Sam Lantinga e colaboradores | janela, entrada, áudio |
| XBE Recomp; XenonRecomp/UnleashedRecomp; ReXGlue | TGP482; hedge-dev; autores do ReXGlue | referências de recompilação de Xbox citadas pelos guias |

Guias de terceiros resumidos em `port-knowledge/ref/README.md` (NextOS: Xbox e PS2/GC/Wii; Mega: guia de compatibilidade PC→ARM Linux) têm o crédito
de cada autor lá; os textos completos não vêm no kit.

Encontrou um crédito faltando ou errado? Corrija aqui e no `tools/README.md`.
