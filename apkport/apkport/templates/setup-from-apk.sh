#!/bin/bash
# setup-from-apk.sh: installs the game from the player's own APK (gamedata/). Route: @@ROUTE@@
# No game file ships with the port. Runs once; to redo it, delete ports/@@PORTNAME@@/.installed
GAMEDIR="${GAMEDIR:-$(cd "$(dirname "$0")/.." && pwd)}"
ROUTE="@@ROUTE@@"
EXPECT_PACKAGE="@@PACKAGE@@"
EXPECT_SHA256="@@SHA256@@"
ABIS="@@ABIS@@"
cd "$GAMEDIR" || exit 1
exec > >(tee "$GAMEDIR/patchlog.txt") 2>&1

fail() { echo "ERROR: $*"; exit 1; }
unz() {  # unz <zip> <dest> [patterns...]
  local z=$1 d=$2; shift 2
  if command -v unzip >/dev/null 2>&1; then unzip -oq "$z" "$@" -d "$d"
  elif command -v python3 >/dev/null 2>&1; then python3 - "$z" "$d" "$@" <<'PY'
import fnmatch, sys, zipfile
z, d, pats = sys.argv[1], sys.argv[2], sys.argv[3:]
with zipfile.ZipFile(z) as f:
    for n in f.namelist():
        if ".." in n or n.startswith("/"):
            continue
        if not pats or any(fnmatch.fnmatch(n, p) for p in pats):
            f.extract(n, d)
PY
  else fail "neither unzip nor python3 on this system"; fi
}

# 1. find the player's copy (.xapk/.apks become a folder of APKs)
for X in gamedata/*.xapk gamedata/*.apks gamedata/*.apkm; do
  [ -f "$X" ] || continue
  echo "opening $X"; unz "$X" gamedata '*.apk' '*.obb'
done
APK=""
for A in gamedata/base.apk gamedata/*.apk; do
  [ -f "$A" ] || continue
  case "$A" in *config.*|*split_*) continue ;; esac
  APK=$A; break
done
[ -n "$APK" ] || fail "put your APK (or XAPK) in ports/@@PORTNAME@@/gamedata/"
echo "APK: $APK"
if command -v sha256sum >/dev/null 2>&1 && [ -n "$EXPECT_SHA256" ]; then
  GOT=$(sha256sum "$APK" | cut -d' ' -f1)
  [ "$GOT" = "$EXPECT_SHA256" ] || echo "WARNING: this APK is a different build from the one used for the port (sha256 $GOT). It may work; if not, see the README."
fi

# 2. choose the ABI this system runs
ABI=""
for want in arm64-v8a armeabi-v7a; do
  case " $ABIS " in *" $want "*) ;; *) continue ;; esac
  if [ "$want" = armeabi-v7a ] && [ ! -e /lib/ld-linux-armhf.so.3 ]; then continue; fi
  ABI=$want; break
done

SPLITS=$(ls gamedata/*config.arm*.apk gamedata/*split_*.apk 2>/dev/null)

case "$ROUTE" in
  unity)
    [ -n "$ABI" ] || fail "the APK has no player for this system (ABIs: $ABIS; armhf: $([ -e /lib/ld-linux-armhf.so.3 ] && echo yes || echo no))"
    if [ -x "$GAMEDIR/runtime/pmu" ]; then
      # official portmaster-unity tool: handles splits, OBB and asset packs
      T=arm64; [ "$ABI" = armeabi-v7a ] && T=armhf
      "$GAMEDIR/runtime/pmu" apk gamedata/ "$GAMEDIR" --target "$T" || fail "pmu apk failed"
    else
      rm -rf lib; mkdir -p lib .x
      for Z in "$APK" $SPLITS; do unz "$Z" .x "lib/$ABI/*"; done
      mv .x/lib/"$ABI"/*.so lib/ 2>/dev/null; rm -rf .x
      [ -f lib/libunity.so ] || fail "libunity.so ($ABI) is not in the APK or in the supplied splits"
      mv -f "$APK" base.apk
      for O in gamedata/*.obb; do [ -f "$O" ] && mv -f "$O" .; done
      sed -e "s/@ABI@/$ABI/" tools/android_package.json.in > android_package.json
      # Mono builds: the Mono config is read relative to the working folder
      [ -f lib/libmono.so ] || [ -f lib/libmonobdwgc-2.0.so ] && unz base.apk . 'assets/bin/Data/Managed/etc/*' 2>/dev/null
    fi ;;
  gamemaker)
    mv -f "$APK" game.port
    echo "game.port ready" ;;
  godot)
    rm -rf game .x; mkdir -p game .x
    unz "$APK" .x 'assets/*'
    if ls gamedata/*.obb >/dev/null 2>&1; then
      for O in gamedata/*.obb; do
        if head -c 4 "$O" | grep -q GDPC; then mv -f "$O" game/game.pck; else unz "$O" .x; fi
      done
    fi
    [ -d .x/assets ] && cp -r .x/assets/. game/ && rm -rf .x
    PCK=$(ls game/*.pck 2>/dev/null | head -1)
    [ -n "$PCK" ] && [ "$PCK" != game/game.pck ] && mv -f "$PCK" game/game.pck
    [ -f game/game.pck ] || [ -f game/project.binary ] || [ -f game/engine.cfb ] || fail "could not find the Godot project (project.binary / .pck)"
    ;;
  love)
    mkdir -p game .x
    unz "$APK" .x 'assets/game.love'
    mv -f .x/assets/game.love game/game.love 2>/dev/null; rm -rf .x
    [ -f game/game.love ] || fail "assets/game.love is not in the APK"
    ;;
  so_loader)
    [ -n "$ABI" ] || fail "the APK has no libraries for this system (ABIs: $ABIS)"
    rm -rf gamelibs .x; mkdir -p gamelibs assets .x
    for Z in "$APK" $SPLITS; do unz "$Z" .x "lib/$ABI/*" 'assets/*'; done
    mv .x/lib/"$ABI"/*.so gamelibs/ 2>/dev/null
    [ -d .x/assets ] && cp -r .x/assets/. assets/
    rm -rf .x
    for O in gamedata/*.obb; do [ -f "$O" ] && mv -f "$O" .; done
    ;;
  *) fail "unknown route: $ROUTE" ;;
esac

# extra game-specific step (optional, written by the porter)
if [ -f "$GAMEDIR/tools/post-setup.sh" ]; then
  bash "$GAMEDIR/tools/post-setup.sh" || fail "post-setup.sh failed"
fi

echo "$ROUTE $ABI $(date 2>/dev/null)" > "$GAMEDIR/.installed"
echo "installed."
