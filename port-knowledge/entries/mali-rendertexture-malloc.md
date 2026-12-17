# Many RenderTextures exhaust RAM through the Mali (GLES) driver's malloc

- Scope: R36S (RK3326, Mali-G31, libmali-bifrost-g31 gbm, dArkOS Debian 13), Unity 2020.3 Mono running through pmunity/ua_host;
  measured in Olija on 2026-12-06. Other Mali/GLES drivers tend to behave the same, but the per-framebuffer value may differ.
- Symptom: OOM on a scene change while the game keeps drawing frames; the Mono heap and the Unity allocator do not grow;
  zram fills at ~25–50 MB/s and what goes there compresses ~3.8:1.
- Measurement that separates the cases (ua_host): `UA_MEM_LEDGER=1` + `UA_DUMP_TEXTURES=req` + a `census.req` file every 5–10 s
  during the ramp-up. The `[mem] malloc: ... in use` line rises together with `RenderTexture N (N created)` in the census.
  Olija: malloc 50 → 709 MB with 129 → 3929 RenderTextures ≈ **173 KB of malloc per RenderTexture** (each one's FBO),
  on top of the texture itself on the GPU (`/sys/kernel/debug/mali0/gpu_memory`).
- Typical cause: an engine that creates one RenderTexture per image (e.g. a PNG "flip" drawing into an RT) or a pool that
  keeps RTs instead of destroying them (Olija: `MGLWrap.deleteTexture` stacks RTs for reuse and never releases them).
- Fix (without changing the image): after drawing into the RT, `new Texture2D(w, h, RGBA32, false)` + `Apply(false, true)`
  (no CPU copy) + `Graphics.CopyTexture(rt, tex)` + `rt.Release()` + `DestroyImmediate(rt)`. First check
  `SystemInfo.copyTextureSupport & RTToTexture`. Anything that reads RT pixels (ReadPixels) is excluded.
  Olija: malloc stayed at 33–60 MB with 5,775 textures; the game got through the change and ran 420 s without OOM, same image.
- Ready to copy: Cecil patch `OlijaBake` in `<ports>/olija/patch/olija-input.cs` (item g).
- Also helped in the same engine: `DestroyImmediate` on the intermediate Texture2D (`Destroy` only releases at the end of the frame).
