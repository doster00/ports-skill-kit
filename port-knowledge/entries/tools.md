# Our tools: what already exists before writing another

- Scope observed: inventory of 2026-12-07. Paths are relative to the hub unless absolute.
- How to recognize the need: you must triage a package, generate a port, measure on the device or work around a common defect.
- Full list with origin and third-party credits: [tools/README.md](../../tools/README.md).

| Tool | Where | What it does |
|---|---|---|
| `swpkg.py` | `tools/switch/` | triage of NSP, ExeFS and NSO without decrypting (build-id, bss, services, imports) |
| `nsz2nsp.py` | `tools/switch/` | NSZ → NSP without keys; check with `swpkg.py nsp --hash` |
| `nvn_extract_src.py`, `nvn_glslc_to_gles.py` | `tools/switch/` | GLSL source embedded in the `.NVN` files → GLSL ES catalog for the T2 loader ([entry](nvn-shaders-embedded-source.md)) |
| `prepare.py` + `build.py` | `<ports>/{aggelos,crypt-custodian}/src/tools/` | NSO image map and verified substitutions over the NextOS runtime (model for the next OpenGL Switch game) |
| `mkromfs.py` | same | builds the RomFS (in Crypt Custodian, 4 KiB aligned for mapping) |
| `pe_triage.py` | `tools/recomp/` | measures an x86-64 PE before thinking about static recompilation |
| `yyc_scan.py` | `tools/recomp/` | `gml_*` × runner boundary in a GameMaker YYC |
| `handheld.py` | `tools/handheld/` | CPU, memory and perf collection on the device |
| `exitwatch.py` | `tools/device/` | Select+Start closes the game via evdev; `exitwatch.py <folder> [process…]` (default `ua_host`) ([entry](select-start-exit.md)) |
| `framesum.py` | `tools/device/` | summarizes ua_host's `UA_FRAME_LOG`: slow frames by cause (GC, swap, page, read) ([entry](unity-pmunity-pitfalls.md)) |
| `raw2png.py` | `tools/device/` | raw rgb/rgba/bgra(x) capture → PNG, `--flip` for glReadPixels |
| vkmemlog | `tools/gpu/vkmemlog/` | intermediate `libvulkan.so` that lists large Vulkan images/buffers/allocations ([entry](droidplay-gpu-memory-measure.md)) |
| `port_clocks.py` (third party) | Infernax zip; copies in `<ports>/{olija,gunbrella,unmetal,torchlight2-nx}` | DDR 666/GPU 520/CPU performance on the RK3326 with 82 °C thermal back-off; restores on exit. The Gunbrella/UnMetal version accepts `GB_GPU_MHZ` and `GB_CPU_MAX_MHZ` |
| apkport | `apkport` (branch `apkport-v2`) | analyzes an APK, picks a route, generates and tests a port |
| portgen | `extras/portgen` | Unity generator (NextOS loaders) and GameMaker |
| rg52rot | `<ports>/rg52rot` | rotates the image on the portrait panel (LD_PRELOAD) |
| Force Close | `extras/forceclose` | START+L3 closes a hung game |
| distributable kit | `kit/montar_kit.py` → `D:/Projetos/ports-skill-kit` | skill + knowledge base + tools without personal data, with credits |

- Limits: each tool was tested in the cases cited in its README; check the version and build before reusing.
  The generic `exitwatch.py` and `raw2png.py` were validated only locally (syntax and sample conversion); the original
  versions ran in the cited ports.
- Source: READMEs of each folder and `PORTS.md`.
