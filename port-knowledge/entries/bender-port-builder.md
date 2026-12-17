# Third-party "Bender Port Builder" ports: why they hang PortMaster and what to take from them

- Scope: a port of Greak: Memories of Azur 1.2.10 (APK, Unity 2022.3.62f2 IL2CPP arm64), Bender 2.7.171,
  target R36S/ArkOS-dArkOS. Read-only analysis on 2026-12-06; not run on a device of ours.
- How to recognize it: a folder with dozens of `BENDER_*_FIXnn.txt`, `unity_probe.aarch64`, `unity_probe_source/unity_probe.c`
  (~17 thousand lines), `audio_bridge/libOpenSLES.so`, `BENDER_INFO/`. The package ships `base.apk` + `unity_payload` (game data).

## What in the launcher (`.sh`) can hang PortMaster/ES

1. **Profile menu on every launch** (`bender_unity_options`): `PortMasterDialogInit` → `PortMasterDialogResult` →
   `PortMasterDialogExit`. On dArkOS the Exit kills only `sudo`; pugwash stays alive and competes with the game for screen/input
   (see [pm-message-pugwash.md](pm-message-pugwash.md)). Disable: `SELECTOR=0` in `BENDER_UNITY_RUNTIME.cfg`.
2. **Exit on error**: any RC≠0 calls `pm_message` (opens pugwash again) and then runs `pm_finish` in a subshell,
   **killing it after 1.5 s**. If pm_finish dies midway, pugwash/gptokeyb and `/dev/shm/portmaster/pm_*` are left behind
   → ES/PortMaster does not come back. This is the most likely cause of the "PortMaster hang".
3. **Changes the system zram and does not undo it** (FIX175): on devices ≤1.2 GB it does `swapoff /dev/zram0`, `reset`, recreates it with
   1536 MiB and sets `vm.swappiness=100`; `auto_cleanup=0` (stays until reboot). `swapoff` with pages in zram can take a while;
   swappiness 100 + a large zram can leave the console "frozen" under pressure. Disable: `BENDER_MEMORY_RESCUE=off`.
   Our rule is the opposite: extra zram per session via `hot_add`, without touching the firmware's own
   ([nextos-adapters-lessons.md](nextos-adapters-lessons.md)).
4. **Volume at 100%**: `amixer sset Playback unmute 100%` and `'Playback Volume' 100%` on the RK817 at every launch.
5. **Network**: `curl` to `connectivitycheck.gstatic.com` before the game (up to 7 s without Wi-Fi).
6. Gptokeyb is started 1 s after the game, by process name; START+SELECT only works if gptokeyb came up.

Minimal fix for anyone who already has the port: `SELECTOR=0` in the cfg; in the `.sh`, `BENDER_MEMORY_RESCUE=off`, remove the
FIX81 volume block and the network preflight, and replace `( pm_finish ) & … kill -KILL` with a plain `pm_finish`.

## The loader (`unity_probe.c`): what is useful and what not to copy

- Loads `libil2cpp/libunity/libmain` with anonymous mmap **RWX + memcpy** (not mapped from the file): ~65 MB of `.so`
  become non-discardable RAM. We prefer mapping from the file ([memory-1gb.md](memory-1gb.md), filemap).
- Ideas usable for `unity6-gles3`/portgen (9 Kings, Children of Morta APK, DREDGE, Battle Chasers):
  - Java Choreographer (`postFrameCallback`) served by an asynchronous thread at 16.6 ms, which **pauses after 120 callbacks
    with no render progress** (avoids a black screen with UnityMain waiting on `pthread_cond_wait`; FIX89→90).
  - `pthread_attr_setstacksize`: the guest size is minimal, only raised on EINVAL (FIX67).
  - Own `dl_iterate_phdr` exposing the hand-mapped modules to libil2cpp's unwinder (we already have an equivalent).
  - TrustManager/X509 with system CAs handed to UnityTLS without "accept all" (FIX71).
  - OpenSL ES → SDL2 (`bender_opensles.c`, 565 lines) and FMOD → SDL2 QueueAudio.
  - Repeated `nativeLowMemory` when `MemAvailable` < 96 MiB (FIX168/177).
- Not to copy: fixed offsets of one specific libil2cpp (e.g. `0x1b670b4`), post-effect bypass, the signature-verification code
  (FIX81/83) was not reused, and the ~100 accumulated "fixes" for other games that run in every port.
