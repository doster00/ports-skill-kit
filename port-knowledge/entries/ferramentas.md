# Ferramentas nossas: o que já existe antes de escrever outra

- Escopo observado: inventário de 07/12/2026. Caminhos relativos ao hub, salvo se absolutos.
- Como reconhecer: precisa triar um pacote, gerar um port, medir no aparelho ou contornar um defeito comum.
- Lista completa com origem e créditos de terceiros: [tools/README.md](../../tools/README.md).

| Ferramenta | Onde | Faz |
|---|---|---|
| `swpkg.py` | `tools/switch/` | triagem de NSP, ExeFS e NSO sem decifrar (build-id, bss, serviços, imports) |
| `nsz2nsp.py` | `tools/switch/` | NSZ → NSP sem chaves; conferir com `swpkg.py nsp --hash` |
| `nvn_extract_src.py`, `nvn_glslc_to_gles.py` | `tools/switch/` | fonte GLSL embutido nos `.NVN` → catálogo GLSL ES do carregador T2 ([entrada](nvn-shaders-fonte-embutido.md)) |
| `prepare.py` + `build.py` | `<ports>/{aggelos,crypt-custodian}/src/tools/` | mapa de imagem do NSO e substituições verificadas sobre o runtime NextOS (modelo para o próximo jogo de Switch com OpenGL) |
| `mkromfs.py` | idem | monta o RomFS (no Crypt Custodian, alinhado em 4 KiB para mapear) |
| `pe_triage.py` | `tools/recomp/` | mede um PE x86-64 antes de pensar em recompilação estática |
| `yyc_scan.py` | `tools/recomp/` | fronteira `gml_*` × runner num GameMaker YYC |
| `handheld.py` | `tools/handheld/` | coleta de CPU, memória e perf no aparelho |
| `exitwatch.py` | `tools/device/` | Select+Start fecha o jogo pelo evdev; `exitwatch.py <pasta> [processo…]` (padrão `ua_host`) ([entrada](select-start-saida.md)) |
| `framesum.py` | `tools/device/` | resume `UA_FRAME_LOG` do ua_host: quadros lentos por causa (GC, swap, página, leitura) ([entrada](unity-pmunity-armadilhas.md)) |
| `raw2png.py` | `tools/device/` | captura crua rgb/rgba/bgra(x) → PNG, `--flip` para glReadPixels |
| vkmemlog | `tools/gpu/vkmemlog/` | `libvulkan.so` intermediária que lista imagens/buffers/alocações Vulkan grandes ([entrada](droidplay-memoria-gpu-medir.md)) |
| `port_clocks.py` (terceiros) | zip do Infernax; cópias em `<ports>/{olija,gunbrella,unmetal,torchlight2-nx}` | DDR 666/GPU 520/CPU performance no RK3326 com recuo térmico 82 °C; restaura ao sair. A versão do Gunbrella/UnMetal aceita `GB_GPU_MHZ` e `GB_CPU_MAX_MHZ` |
| apkport | `apkport` (ramo `apkport-v2`) | analisa APK, escolhe rota, gera e testa port |
| portgen | `ferramentas/portgen` | gerador Unity (loaders NextOS) e GameMaker |
| rg52rot | `<ports>/rg52rot` | gira a imagem no painel em retrato (LD_PRELOAD) |
| Force Close | `ferramentas/forceclose` | START+L3 fecha jogo travado |
| kit distribuível | `kit/montar_kit.py` → `D:/Projetos/ports-skill-kit` | skill + base + ferramentas sem dados pessoais, com créditos |

- Limites: cada ferramenta foi testada nos casos citados no README dela; confira versão e build antes de reutilizar.
  `exitwatch.py` genérico e `raw2png.py` foram validados só localmente (sintaxe e conversão de amostra); as versões
  originais rodaram nos ports citados.
- Fonte: READMEs de cada pasta e `PORTS.md`.
