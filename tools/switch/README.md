# Tools for Nintendo Switch ports

Route and decisions: [port-knowledge/entries/switch-nso-native.md](../../port-knowledge/entries/switch-nso-native.md).

## swpkg.py — triage without decrypting

Python 3.8+, no dependencies. Read-only; never writes to the user's package.

| Command | Input | Shows |
|---|---|---|
| `python swpkg.py nsp <file.nsp> [--hash]` | NSP (PFS0) | inner files, type/version/base from `.cnmt.xml`, key generation, size and SHA-256 of each NCA against the manifest |
| `python swpkg.py exefs <folder>` | already-extracted ExeFS (`main`, `sdk`, `subsdk*`, `rtld`, `main.npdm`) | title, main thread stack, address-space type, **Horizon services requested** (SAC list), summary of each NSO and imports that no module exports (the host must provide them) |
| `python swpkg.py nso <file> [--imports] [--out folder]` | one NSO | build-id (identifies the version), size of text/ro/data/**bss**, hash check, MOD0, imports grouped by namespace (`nn::fs`, `nn::hid`, `nvn`…); `--out` writes the decompressed segments for analysis |

All accept `--json` to keep the output in the port's experiment.

## nsz2nsp.py — NSZ → NSP without keys

`python3 -I nsz2nsp.py <input.nsz> <output.nsp>` (Python 3.14+ for `compression.zstd`, and `cryptography`; runs on WSL).
The NCZ stores the sections already decrypted with each one's AES-CTR key/counter; the script decompresses and re-encrypts, producing the
original NCA. Always verify with `swpkg.py nsp <output.nsp> --hash` (SHA-256 against `.cnmt.xml`). First use: Crypt Custodian.

## Where the ExeFS comes from

The NCAs in an NSP/XCI are encrypted. **The base does not decrypt packages and does not use keys downloaded from the internet** (same rule
as [protection and licensing](../../port-knowledge/entries/protection-and-licensing.md)).
Accepted paths, all starting from the user's own console with the game they own:

- dump the ExeFS/RomFS directly on the Switch (e.g. nxdumptool, the option to extract the ExeFS and RomFS of the installed title, with the update applied);
- keys extracted from the user's own console, used by the user, on their own machine, with the tool of their choice.

The agent receives only the already-extracted folder. Put it in `<ports>/<port>/gamedata/exefs/` and `gamedata/romfs/`
(never in the final package) and run `swpkg.py exefs` before anything else: the build-id of `main` tells you whether the
chosen profile/runtime is for the same version.

## nvn_extract_src.py and nvn_glslc_to_gles.py — NVN shaders with embedded source

When the `.NVN`/`.bnsh` was compiled with debugging (GLSLC magic `0x19866891`, text `#MSDB: (...:SOURCE_FILE)"`),
the original GLSL source is inside it. Do not translate SASS/Maxwell: extract it and generate GLSL ES.

- `python -I nvn_extract_src.py <.NVN folder> <output>`: source + includes, NVvp/NVfp assembly (`#var`) and `!!SPA` per program, `index.json`.
- `python -I nvn_glslc_to_gles.py <.NVN folder> <GLES include> <original include name> <nvn_shader_sources.h> [--fixups x.py] [--work folder]`:
  swaps the platform include, preprocesses (cpp on WSL), validates (glslangValidator) and generates the GLSL ES 3.20 catalog with the
  identity sha256(code)+sha256(control) used by the T2/NextOS loader. Attribute locations come from `#var ATTRn`.
- Origin: doster00's Torchlight II (Switch) port, 2026-12-07. Lesson: `port-knowledge/entries/nvn-shaders-embedded-source.md`.
