# Third-party guides (reference)

Local copies, read-only. The numbers are **theirs**, measured on their devices. Check the scope (GPU, driver, device)
before applying anything. The lessons that apply to our ports were moved to `../entries/` (list below).
Do not redistribute these files without credit. The Xbox guide allows educational use with credit (chapter 9.6). The Mega
guide carries no license.

| file | author, date | subject | what is already in the base |
|---|---|---|---|
| `nextos-guia-ps2-gc-wii.html` / `.txt` | NextOS, read 2026-11-29 | PS2, GameCube and Wii ports by recompilation (NSMBW on Aurora ES2, Metroid, Star Fox, MH Tri, RE4) on a Mali-450 TV box | NSMBW: `ESTADO-VGX.md` 0.16; copies and targets: `entries/mali-tiler-targets-copies.md` |
| `nextos-guia-xbox.md` | NextOS, received 2026-11-30 | Original Xbox (XBE Recomp by TGP482 + GLES 2) and Xbox 360 (XenonRecomp, ReXGlue, UnleashedRecomp + Vulkan). Mali-450 and Mali-G31 (Amlogic S4 TV box; a lab test on an RK3326 R36T) | `entries/find-the-ceiling-and-measure.md`, `entries/mali-tiler-targets-copies.md`, `entries/recomp-thread-cadence.md`, `entries/vulkan-mali-g31-driver.md`, `ROUTES.md` |
| `mega-guia-compat-pc-arm-linux.md` | Mega, revision of 2026-11-17 | PC games on ARM Linux (R36S, RG351P; ArkOS, dArkOS, AmberELEC, muOS, ROCKNIX, Knulli): feasibility, BYO-DATA, launcher, exit, audio, package | `entries/delivery-package-checklist.md` |

## Where to read each subject in the Xbox guide (approximate lines)

- 1.5 FBO and copies on a tiled GPU (l. 926); 1.6 summary for GLES 3 / Mali-G31 (l. 1047)
- 2 port checklist, from triage to package (l. 1103); 2.7 process mistakes (l. 2011)
- 4 audio: DirectSound replaced by a software mixer (l. 2689)
- 5 cores, frequency, temperature, preemptions (l. 3033); 5.8 recommendations for handhelds (l. 3431)
- 6 a team of AIs across several terminals (l. 3449)
- 7 GLES 3 and Vulkan on Mali-G31, Xbox 360 (l. 3644); 7.3 the G31 Vulkan stack (l. 3774); 7.6 recompilation pitfalls (l. 4035)
- 8 FPS recipe, with what paid off and what did not (l. 4130); 8.8 measurement method (l. 4392); 8.9 rejected ideas (l. 4429)
- 9 recompilation license and BYO-DATA (l. 4469)
