# Ferramentas comuns dos ports

Tudo aqui é código nosso (doster00), salvo onde dito. Ferramentas de terceiros que usamos ficam na tabela do fim,
com autor e onde obter; não as copie para cá sem licença que permita. Créditos completos: `CREDITOS.md` do kit
(gerado por `kit/montar_kit.py`).

| Pasta / arquivo | Roda em | Faz | Origem |
|---|---|---|---|
| `handheld/handheld.py` | PC + aparelho (SSH) | `probe`, `collect` (CPU por thread, memória, temperatura, falhas de página), `profile` (perf), `compare` | base, nov/2026 |
| `switch/swpkg.py` | PC | triagem de NSP/ExeFS/NSO sem decifrar (build-id, bss, serviços, imports; ZBIC com pacote `zbic`) | Crypt Custodian, Aggelos |
| `switch/nsz2nsp.py` | WSL (Python 3.14) | NSZ → NSP sem chaves, conferido por hash | Crypt Custodian |
| `switch/nvn_extract_src.py`, `nvn_glslc_to_gles.py` | PC + WSL | fonte GLSL embutido nos `.NVN` → catálogo GLSL ES | Torchlight II (Switch) |
| `recomp/pe_triage.py` | PC | mede um PE x86-64 antes de pensar em recompilação estática | RE1 HD, Animal Well |
| `recomp/yyc_scan.py` | PC | fronteira `gml_*` × runner num GameMaker YYC | Berserk Boy, Death's Gambit |
| `device/exitwatch.py` | aparelho | Select+Start fecha o jogo lendo o evdev direto (quando o gptokeyb2 não vê o combo) | Infinitevania, Olija, Haiku |
| `device/framesum.py` | PC | resume o `UA_FRAME_LOG` (quadro a quadro: GC, swap, falta de página, leitura, calor) | Olija |
| `device/raw2png.py` | PC | captura crua rgb/rgba/bgra → PNG sem dependências | Crypt Custodian, Animal Well |
| `gpu/vkmemlog/` | aparelho | `libvulkan.so` intermediária que registra imagens/buffers/alocações Vulkan grandes | Chained Echoes |

Projetos maiores, fora desta pasta: `apkport` (`apkport`, ramo `apkport-v2`),
`portgen`, `rg52rot`, `forceclose` (`<ports>/<nome>`), gerador de projeto em `../port-template/`.

## Ferramentas de terceiros que usamos (não incluídas)

| Ferramenta | Autor / projeto | Para quê |
|---|---|---|
| portmaster-unity (pmunity, `ua_host`) | wild1walker (original); fork ruslan-k | Unity de PC/APK no Linux ARM |
| gmloader-next | JohnnyonFlame e colaboradores (PortMaster) | GameMaker VM (`.droid`) |
| PortMaster (`control.txt`, gptokeyb2, pugwash) | equipe PortMaster | launcher, controles, empacotamento |
| box64 / box86 | ptitSeb e colaboradores | x86/x86-64 em ARM |
| Wine | projeto Wine | Windows |
| nextos_ports_android, adaptadores 20XX/PORTLANDIA/T2 (GPL3) | NextOS Ports (github.com/NextOs-Ports; autor "testing" e equipe) | loaders de APK e Switch nativo |
| DroidPlay | enjoyerofslop (github.com/enjoyerofslop/droidplay-core) | Switch NVN → Vulkan |
| `port_clocks.py` | pacote Infernax/PvZ Fusion de terceiros (autor não identificado no arquivo) | DDR/GPU/CPU fixos com recuo térmico no RK3326 |
| malisx2 | bmdhacks (github.com/bmdhacks/malisx2) | libmali alternativa do R36S (Vulkan) |
| nxnative | seedds (github.com/seedds/nxnative) | referência de Switch nativo |
| port Animal Well (recomp x86-64 → GLES) | bbbreaddd (github.com/bbbreaddd/animalwell-port) | referência de recompilação estática |
| Il2CppDumper (`recomp/il2cppdumper/`, v6.7.46 MIT; não lê metadata v39/Unity 6000.3) | Perfare | nomes e offsets de IL2CPP |
| dxbc-spirv, SPIRV-Cross, glslang | doitsujin; Khronos | shaders D3D9 → GLSL ES |
| innoextract | Daniel Scharrer | instaladores GOG |
| nxdumptool, Lockpick_RCM | DarkMatterCore; shchmue | dump do próprio Switch |
