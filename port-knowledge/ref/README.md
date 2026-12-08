# Guias de terceiros (referência)

Cópias locais, só leitura. São números **deles**, medidos nos aparelhos deles. Antes de aplicar, confira o escopo
(GPU, driver, aparelho). As lições que valem para os nossos ports foram passadas para `../entries/` (lista abaixo).
Não redistribua estes arquivos sem os créditos. O guia Xbox permite uso educativo com crédito (cap. 9.6). O guia do Mega
não traz licença.

| arquivo | autor, data | assunto | o que já está na base |
|---|---|---|---|
| `nextos-guia-ps2-gc-wii.html` / `.txt` | NextOS, lido em 29/11/2026 | ports de PS2, GameCube e Wii por recompilação (NSMBW sobre Aurora ES2, Metroid, Star Fox, MH Tri, RE4) em TV box Mali-450 | NSMBW: `ESTADO-VGX.md` 0.16; cópias e alvos: `entries/mali-tiler-alvos-copias.md` |
| `nextos-guia-xbox.md` | NextOS, recebido em 30/11/2026 | Xbox original (XBE Recomp de TGP482 + GLES 2) e Xbox 360 (XenonRecomp, ReXGlue, UnleashedRecomp + Vulkan). Mali-450 e Mali-G31 (TV box Amlogic S4; teste do Fable num R36T RK3326) | `entries/achar-o-teto-e-medir.md`, `entries/mali-tiler-alvos-copias.md`, `entries/recomp-cadencia-threads.md`, `entries/vulkan-mali-g31-driver.md`, `ROUTES.md` |
| `mega-guia-compat-pc-arm-linux.md` | Mega, revisão de 17/11/2026 | jogos de PC para ARM Linux (R36S, RG351P; ArkOS, dArkOS, AmberELEC, muOS, ROCKNIX, Knulli): viabilidade, BYO-DATA, launcher, saída, áudio, pacote | `entries/pacote-entrega-checklist.md` |

## Onde ler cada assunto no guia Xbox (linhas aproximadas)

- 1.5 FBO e cópias numa GPU de tiles (l. 926); 1.6 resumo para GLES 3 / Mali-G31 (l. 1047)
- 2 checklist do port, da triagem ao pacote (l. 1103); 2.7 erros de processo (l. 2011)
- 4 áudio: DirectSound trocada por mixer de software (l. 2689)
- 5 núcleos, frequência, temperatura, preempções (l. 3033); 5.8 recomendações para portátil (l. 3431)
- 6 equipe de IAs em vários terminais (l. 3449)
- 7 GLES 3 e Vulkan no Mali-G31, Xbox 360 (l. 3644); 7.3 pilha Vulkan do G31 (l. 3774); 7.6 armadilhas de recompilação (l. 4035)
- 8 receita de FPS, com o que rendeu e o que não rendeu (l. 4130); 8.8 método de medição (l. 4392); 8.9 rejeitados (l. 4429)
- 9 licença e BYO-DATA de recompilação (l. 4469)
