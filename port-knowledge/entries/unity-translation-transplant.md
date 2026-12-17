# Unity: carrying a language from one game version to another (without changing code)

Case: Infernax (Switch). The quick third-party port (NextOS T2 runtime) only accepts v0; PT-BR only exists in update v327680
(another Unity, other code). Measured and confirmed on the RG43H on 2026-12-13/14. Scripts: `<ports>/infernax/scripts/`.
The game files come only from the user's own copy; the result contains game data: personal use, do not distribute.

## When it fits
- The runtime/loader is tied to one version (segment sizes, offsets) and the language is in **data**, not in code.
- The game loads the text table by name (`Resources.Load("localization/<code>")`; see the ResourceManager container in
  `globalgamemanagers`). If the old code does not offer the language, **write the new text over a table it does offer**
  (in Infernax: `it`). The menu label stays the old one.

## Steps
1. `romfs_tool.py list/extract` (T2's romfs.section: level 3 at `ROMFS_BASE=0x60000`); compare files between versions.
2. Tables: MonoBehaviours in `resources.assets` (name = language code, array of strings). The order changes between versions:
   match by the content of other languages (de+es → 1,827/1,836 exact), the rest by approximation; a sentence with de==es = untranslated,
   keep the old version's.
3. `make_ptbr.py` writes with UnityPy. **UnityPy uses LZ4HC level 9 and the bundle grows ~2.4%**; with level 12 it came out smaller than the original.
4. T2 only checks the section **size** (the hash in the `ROMFS_OPEN` log is a compiled constant): `romfs_replace.py` rewrites the file
   at the same offset (must be ≤) and adjusts the size in the file table.
5. Saved language: in Infernax, `"language":"<code>"` in `saves/options.666`.

## Traps
- A test on a separate copy only over SSH is not what the user opens from the menu: install into the menu's port (with `.orig`) before asking for a test.
- Font: check accented glyphs by capture (in Infernax the `Ã` came out right).
