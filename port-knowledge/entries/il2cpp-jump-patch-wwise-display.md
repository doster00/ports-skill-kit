# IL2CPP patching by jump, Wwise boot scene and "display busy" in the dtr loader

Generic lessons from Unity IL2CPP APKs on the `dtr-loader` (RG43H, Dec 2026). The policy in
[protection-and-licensing.md](protection-and-licensing.md) applies: never redirect code that decides license, account,
subscription or entitlement.

## A 16-byte absolute jump can corrupt a short neighbouring method
An absolute jump (`ldr x16, #8; br x16; .quad target`) takes **16 bytes**. IL2CPP often emits 8-byte stubs
(`mov w0,#x; ret`) right before another method; a jump written over the stub overflows into the next method and gives
`SIGILL (ILL_ILLOPC)` at its start (the `*pc` is the `.quad` of another target).
**Guard:** before writing the jump, look for `ret` (`0xd65f03c0`) in the first 4 instructions of the method; if found, it is a
short stub: do not redirect it. Valid for any 16-byte jump patch in IL2CPP code. (`DTR_NOOP` writes only a 4-byte `ret`
and does not have this risk.)

## Wwise `CSharp_WakeupFromSuspend` kills the boot scene
A boot scene that calls `AkSoundEnginePINVOKE.CSharp_WakeupFromSuspend` without `libAkSoundEngine.so` loaded as a loader
module throws `EntryPointNotFoundException` inside the coroutine: boot dies, black screen. Loading the lib
(`DTR_LOAD_LIBS=libAkSoundEngine.so` + `DTR_JNI_ONLOAD=libAkSoundEngine.so`, it has `JNI_OnLoad`) resolves the entry points.
Without OpenSL ES the native Wwise init then calls a null symbol (SIGSEGV): load the OpenSL ES module first
([dtr-native-lib-opensl-aasset.md](dtr-native-lib-opensl-aasset.md)).

## Black title with the boot complete: missing shader variants
`Desired shader compiler platform 5 is not available in shader blob` plus `invalid pass index` on post-processing shaders
means the build stripped the variants for this platform. Post-processing (Bloom, AO, chromatic aberration) may not draw;
investigate the renderer as a separate phase (disable post-processing, force a variant).

## Image diagnosis while the display is busy
If another game holds `/dev/dri/card0`, the loader log fills with `Could not queue pageflip: -16` (EBUSY), the frame probe
reads 0% non-black and `kmsgrab` captures the OTHER game. Check `sudo fuser -v /dev/dri/card0` before blaming the renderer
(do not kill the other game without the user's word).
