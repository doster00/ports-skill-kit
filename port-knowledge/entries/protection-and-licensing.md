# When to stop: protection, licensing and activation

**Rule.** We only port games the user legitimately owns, from an original, unmodified copy. We never remove, disable, emulate
or work around a protection, license check, subscription/account gate, DRM or online activation, and we never use a copy
where someone else already did (repacks, "MOD"/"patched"/"cracked" APKs). When one of these shows up, stop the route,
explain why, and ask for an unprotected build from the publisher (another store, a DRM-free PC release). Ports ship only
our own code and launch scripts; never the game, its data or any of its binaries.

## Signals that stop the route

| Signal | Where to see it | Action |
|---|---|---|
| PairIP (`libpairipcore.so`, `com/pairip`, `DT_INIT` calling `ExecuteProgram` in a small extra R+X segment) | `apkport analyze`, `portgen` (both block) | stop; ask for a build without PairIP |
| Modified APK: repack marker libraries, extra mod-menu `.so`, file name with `mod`/`modded`/`cracked`/`patched` | `apkport analyze`, `portgen` (both block) | stop; ask for the original copy |
| Subscription or account gate (game-subscription catalogs, store login required before the title menu) | log stops at the login/subscription screen | stop; the store edition from the studio may work |
| Play Integrity / server-side token check (`PlayIntegrityManager`, `SendTokenToBackend`, `VerifyToken`) | `global-metadata.dat` strings, loader log | stop |
| Google Play licensing (LVL), `CHECK_LICENSE`, anti-piracy classes | analyzer warning | continue only if the game never checks; if it stops at the check, stop |
| Licensed/activated third-party packages (license file with token + binary hash) | package files | use only the options the author exposes; do not modify the binary |
| Recompilation that needs the original disc/executable | hash check | accept only the hash of an unmodified dump |

## What is acceptable

- Reporting "offline" or "login cancelled" to an optional online feature, when the game itself allows playing offline.
  Simulating a *successful* login, purchase, subscription or integrity result is not acceptable.
- Running a PC build without its store client when the game has no license check (for example a stub that only reports
  "no store" so the game does not hang waiting for the client).
- Stubbing middleware that is missing on Linux (analytics, crash reporters, ads) so the game does not crash, as long as no
  license, account or entitlement decision depends on it.

## Why the native-PairIP case cannot be "fixed"

With native PairIP the game `.so` has part of its relocations removed and the values scrambled; they are restored only by
the protection's VM after its checks pass. In a loader everything seems to work (constructors, `android_main`, GLES context)
and the game crashes later reading a garbage pointer in static data. Making it work would mean satisfying or recreating
those checks, which is circumvention. Detect it before writing a loader: import of `ExecuteProgram` plus a `DT_INIT` in a
small executable segment means native PairIP.

## Incomplete downloads

An APK without its Play Asset Delivery packs or OBB is incomplete: check `assets/bundle*.json`/split list and the sizes
before promising a test. Never download missing packs; the complete game comes from the user.
