# Tracing terrain atlases in VGX

In New Super Mario Bros. Wii, the Pa1 RGB5A3 file is 512 KiB. The terrain draw in World 1-2 uses a 1024×1024 RGB5A3 atlas, which takes 2 MiB. Filtering draws by size and by the disk file's signature lost the real resource.

Confirm stage and area, then inventory the descriptors used by the draws before choosing the readback target. Record guest address, format, dimensions, resource ID and guest memory hash. Compare the screen capture with the hash of the resource read back from the GPU to locate the divergence.

Scripts and patches in `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/`. `run-pa1-on-rg43h.sh` opens an isolated profile and copies the Dawn cache to avoid recompiling part of the shaders. `hash-live-pa1.py` reads the descriptors from the log and prints hashes of the RGB5A3 textures in RAM.
