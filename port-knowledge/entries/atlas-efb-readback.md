# Incorrect atlas after EFB copies

When two GX backends draw the same terrain with different textures, compare the guest address, format, dimensions and hash
of the draw's GX bytes. Do an RGBA8 readback of the resource actually bound and compare it with the CPU decode. In Dawn, the
probe must reserve `CopySrc` at creation and keep the draw's handle until the readback. In GLES, check the bound texture ID
and the row orientation.

Record the destination address, stride and rectangle of every EFB copy that lands in the atlas. Compare the hashes inside and
outside the rectangles to tell localized changes from diverging content in the rest of the texture. Frontend target selection
needs extra proof of the texels written in the backend.

On NSMB Wii, World 1-2 on the RG43H, Dawn repeated the CPU-decode hash and VGX diverged with the same GX bytes. The trace found
six internal rectangles equal in both backends. No recorded copy started at the atlas base. The Dawn trace covered only GPU
patch candidates.

Probes and logs in the local directory `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/`. Use
`build-pa1-efb.sh` to reproduce the instrumentation and `compare-pa1.py` to pair the draw records.

In the masked test on the RG43H, VGX kept outside the rectangles the hash of the previous upload (`00447c40c4932dcf`). Decoding
from RAM at the first draw gave `afb349c72245f6d1` with the same mask. The full hash changed between upload and draw. Pair by
guest address, resource ID and GL name, and compare the last upload before the draw. To reproduce, use `build-pa1-mask.sh`,
`run-pa1-mask-on-rg43h.sh` and `collect-pa1-mask.sh` in the directory above. Collection produces hashes only. The next test is
to force atlas revalidation at the area transition.

The A/B confirmed that revalidating at the first draw, going straight through the full slot resolution and ignoring the
generation and epoch shortcuts when computing the hash, re-queues the correct texels. On the RG43H, the outer hash became
`afb349c72245f6d1` and the KMS capture confirmed the correct terrain. The probe proves retention of old content without
isolating which shortcut caused it. Reproduce with `build-pa1-revalidate.sh`, `run-pa1-revalidate-on-rg43h.sh` and
`collect-pa1-revalidate.sh` in the directory above. The KMS capture produces 1024×768 RGB24, convertible with `tools/device/raw2png.py`.

## Null A/B: check that the option reaches the code (2026-12-15, NSMBW)

VGX's `GXV_TEXTRUST=0/verify` only act in `InvalidateAllTextures()`, which was never called because `WriteBP` discarded BP 0x66
(`GXInvalidateTexAll`). Two "no effect" A/Bs were null. Before discarding a hypothesis because of an environment variable,
grep for who calls the code it controls, or log a counter showing the path ran.
Fix and candidate: `<ports>/nsmbw-recomp/rg43h/vgx-tools/out/rg43h-tile-ab-20261211/build-texinv.sh`. Result: with 0x66 enabled and `GXV_TEXTRUST=verify`, the log flagged the changed texture without warning (1024x1024 RGB5A3 atlas) and re-uploaded it; terrain ok on the device.
