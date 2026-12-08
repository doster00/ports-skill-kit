# Switch NVN no R36S: runtime NVN→GLES (NextOS) × DroidPlay NVN→Vulkan

Escopo: jogos de Switch com NVN (Unity, engines próprias) no R36S/RK3326 (Mali-G31, 1 GB). Medido/lido em 07/12/2026.

## Caso Infernax (mesmo jogo, mesma base Switch v0)
| | Nosso (`<ports>/infernax`) | Pacote de terceiros (`Downloads/INFERNAX.zip`, "Port v2", revisão de 06/12/2026) |
|---|---|---|
| Runtime | DroidPlay NVN→**Vulkan** (libmali r13, Vulkan 1.0) | `infernax-nx`: NVN→**GLES 3.2** (EGL/libGLESv2, glibc ≥ 2.27, sem Vulkan) |
| Resolução interna | URP `m_RenderScale=0.75` de 1080p = 1440x810 | `ZERO_RENDER_SCALE=4`: alvos a 1/4 → **480x270** (resolução nativa do pixel art), shaders corrigidos (`gl_FragCoord * zero_render_scale_xy`, `TextureSizeUnscale`) |
| Shaders | traduzidos para SPIR-V em tempo de carga | 494 GLSL ES pré-traduzidos e otimizados embutidos (`IX_SHADER_OPT`, `IX_SHADER_CACHE`) |
| Específico do jogo | nada | `IX_SPRITE_BATCH` (junta sprites), ASTC tratado (`IX_ASTC_*`), cache de VBO estável, estado GL rastreado sem `glGet`, GL em thread própria com quadro assíncrono, descarte de depth ao sair de cada passe |
| Clocks | governor do sistema (GPU 400–520 ondemand, DDR 528 ondemand) | `port_clocks.py`: **GPU 520 MHz e DDR 666 MHz fixos**, CPU performance, recuo térmico a 82 °C (DDR 84 °C), volta abaixo de 78 °C após 45 s |
| Memória | zram do firmware (511 MB) chegou a 485 MB | `memory-reserve.sh`: page-cluster 0, swappiness 100, min_free 16 MB, zram extra por `hot_add` até ~1 GB lógico, restaura tudo |
| Resultado declarado | R36S ~15–16 q/s em menus/abertura | 56,2 q/s médios em partida **no R36 Max 720x720**; R36S 640x480 "pendente de prueba física" (ainda não medido por nós) |

Ordem provável do ganho: (1) 9× menos pixels (480x270 contra 1440x810), (2) GLES maduro no Mali-G31 contra Vulkan da libmali r13 +
a camada de replay do DroidPlay (descritores, pipelines, cópias), (3) otimizações de draw específicas do jogo, (4) GPU/DDR fixos.

## O que aplicar em outros ports
- **Resolução interna = resolução nativa do conteúdo**; em pixel art, 1/4 de 1080p não perde nada.
- `port_clocks.py` (GPU 520, DDR 666, guarda térmica) e `memory-reserve.sh` são genéricos (zip do Infernax; ver também
  [adaptadores-nextos-licoes.md](adaptadores-nextos-licoes.md)). Script nosso equivalente: `<ports>/torchlight2/scripts/r36s-clocks.sh`.
- Para NVN no R36S, a rota NVN→GLES ([switch-recomp-nativo-portlandia.md](switch-recomp-nativo-portlandia.md)) tende a render muito
  mais que DroidPlay/Vulkan; DroidPlay fica para o RG43H (Mali-G52) ou quando não houver runtime GLES.
- Pacote de terceiros traz dados do jogo preparados: só estudo, nunca redistribuir.
