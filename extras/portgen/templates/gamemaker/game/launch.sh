#!/bin/bash
set -u
PORT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
cd -- "$PORT_DIR" || exit 1
if [ "${DTR_DISPLAY_LOCK_HELD:-0}" != 1 ]; then exec 9>/tmp/ports-android-display-$(id -u).lock; flock -n 9 || exit 3; fi
exec >launch.log 2>&1
date -Is
REPORT=${DTR_REPORT:-$PWD/reports}
mkdir -p "$REPORT" reports home save
bash ./zram-session.sh start "$REPORT" || echo "[port] optional zram unavailable"
game_pid=
memory_watch=
exit_watch=
finish(){
 result=$?; trap - EXIT
 if [[ -n $memory_watch ]];then kill "$memory_watch" 2>/dev/null || true;wait "$memory_watch" 2>/dev/null || true;fi
 if [[ -n $exit_watch ]];then kill "$exit_watch" 2>/dev/null || true;wait "$exit_watch" 2>/dev/null || true;fi
 if [[ -n $game_pid ]] && kill -0 "$game_pid" 2>/dev/null;then
  kill -TERM "$game_pid" 2>/dev/null || true
  for i in {1..10};do kill -0 "$game_pid" 2>/dev/null || break;sleep .2;done
  kill -KILL "$game_pid" 2>/dev/null || true;wait "$game_pid" 2>/dev/null || true
 fi
 bash ./zram-session.sh stop "$REPORT" || true
 if [[ -f $REPORT/gpu-directory ]];then
  gpu=$(cat "$REPORT/gpu-directory")
  if [[ $gpu =~ ^/dev/shm/port-gpu-[0-9]+$ && -d $gpu ]];then rm -rf "$gpu";fi
 fi
 exit "$result"
}
trap finish EXIT
trap 'exit 143' TERM INT

# First run (or new APK/OBB): packs the runner and the game data into game.port, showing progress on screen
TTY=/dev/tty1
sudo -n chmod 666 "$TTY" 2>/dev/null || true
[ -w "$TTY" ] || TTY=/dev/null
if ! python3 ./setup.py --check; then
 printf '\033c\n  @@NAME@@ - preparing the game from its files\n\n' >"$TTY"
 python3 -u ./setup.py 2>&1 | tee "$TTY"
 ok=${PIPESTATUS[0]}
 if [ "$ok" != 0 ]; then
  printf '\n  Could not prepare the game (details in @@SLUG@@/setup.log).\n  Returning to the menu in 15 s...\n' >"$TTY"
  sleep 15; printf '\033c' >"$TTY"; exit 7
 fi
 sleep 2; printf '\033c' >"$TTY"
fi
for f in gmloadernext.aarch64 gmloader.json game.port; do
 [ -e "$f" ] || { echo "[port] missing $f"; exit 7; }
done
chmod +x gmloadernext.aarch64 exit-watch 2>/dev/null || true
# exit-watch ships prebuilt (aarch64); if missing, build it from the .c when the device has gcc
if [ ! -x exit-watch ] && command -v gcc >/dev/null; then gcc -O2 -o exit-watch exit-watch.c 2>/dev/null || true; fi

# Resolution: the device screen one (fb0); portrait panel (e.g. 720x1280) => swap (the system SDL rotates the image).
# Force: PORT_RES=640x480. The GameMaker runner tells the game 1024x768 (4:3) if nobody says otherwise: patch-yoyo.py writes the
# real resolution into a copy of libyoyo.so (cached per resolution in .runtime/) and the copy goes to lib/arm64-v8a/.
RES=${PORT_RES:-}
if [ -z "$RES" ]; then
 RES=$(tr ',' 'x' </sys/class/graphics/fb0/virtual_size 2>/dev/null || true)
 case "$RES" in [0-9]*x[0-9]*) ;; *) RES=1280x720;; esac
 if [ "${RES#*x}" -gt "${RES%x*}" ] 2>/dev/null; then RES=${RES#*x}x${RES%x*}; fi
fi
W=${RES%x*}; H=${RES#*x}
echo "[port] resolution reported to the game: ${W}x${H}"
RT=".runtime/${W}x${H}"
if [ ! -f "$RT/arm64-v8a/libyoyo.so" ]; then
 python3 ./patch-yoyo.py game.port "$W" "$H" "$RT/arm64-v8a/libyoyo.so" || echo "[port] warning: could not adjust the runner; using the original (4:3)"
fi
# the loader prefers lib/arm64-v8a/libyoyo.so (port folder) over the game.port runner; the card does not accept symlinks: copy
if [ -f "$RT/arm64-v8a/libyoyo.so" ]; then
 cmp -s "$RT/arm64-v8a/libyoyo.so" lib/arm64-v8a/libyoyo.so || cp "$RT/arm64-v8a/libyoyo.so" lib/arm64-v8a/libyoyo.so
else
 rm -f lib/arm64-v8a/libyoyo.so
fi

# FIRMWARE Mali (matches the kernel): temporary folder with links to the EGL/GLES libraries
unset LD_PRELOAD
SOC=$(tr '\0' ' ' </proc/device-tree/compatible 2>/dev/null || true)
echo "[port] SoC: ${SOC:-unknown}"
case "$SOC" in *rk3326*|*px30*) PREF='g31';; *rk3562*) PREF='g52';; *) PREF='';; esac
L=/usr/lib/aarch64-linux-gnu
MALI=${DTR_MALI:-}
if [ -z "$MALI" ] && [ -n "$PREF" ]; then
 MALI=$(ls "$L"/libmali-bifrost-"$PREF"-*.so 2>/dev/null | grep -v gbm | head -1 || true)
 [ -n "$MALI" ] || MALI=$(ls "$L"/libmali-bifrost-"$PREF"-*.so 2>/dev/null | head -1 || true)
fi
[ -n "$MALI" ] || MALI=$L/libMali.so
[ -e "$MALI" ] || MALI=$L/libmali.so.1
[ -e "$MALI" ] || MALI=$(ls "$L"/libmali*.so* 2>/dev/null | head -1 || true)
[ -n "$MALI" ] && [ -e "$MALI" ] || { echo "[port] firmware Mali not found in $L"; exit 5; }
REAL=$(readlink -f "$MALI")
echo "[port] firmware Mali: $REAL"
gpu="/dev/shm/port-gpu-$$"
mkdir -m 700 "$gpu"
for name in libMali.so libmali.so libEGL.so libEGL.so.1 libGLESv2.so libGLESv2.so.2 libGLESv1_CM.so.1 libgbm.so libgbm.so.1 libmali-bifrost-g31-rxp0-gbm.so;do ln -s "$REAL" "$gpu/$name";done
printf '%s\n' "$gpu" >"$REPORT/gpu-directory"

export SDL_VIDEO_EGL_DRIVER="$REAL" SDL_VIDEO_GL_DRIVER="$REAL" SDL_VIDEODRIVER=kmsdrm SDL_AUDIODRIVER=alsa
export SDL_GAMECONTROLLERCONFIG_FILE="$PORT_DIR/controls/gamecontrollerdb.txt"
# built-in controller not in the database (another device): same layout as the RG52mini; whatever the system already exports is kept
PADMAP=$(python3 ./padmap.py controls/gamecontrollerdb.txt 2>/dev/null || true)
if [ -n "$PADMAP" ]; then
 echo "[port] controller not in the database, using the default layout: ${PADMAP%%,*}"
 export SDL_GAMECONTROLLERCONFIG="${SDL_GAMECONTROLLERCONFIG:+$SDL_GAMECONTROLLERCONFIG$'\n'}$PADMAP"
fi
export SDL_GAMECONTROLLER_USE_BUTTON_LABELS=0 MALLOC_ARENA_MAX=2
export HOME="$PWD/home" XDG_CONFIG_HOME="$PWD/home/.config" XDG_DATA_HOME="$PWD/home/.local/share"
export LD_LIBRARY_PATH="$gpu:$PWD/lib:/usr/lib/aarch64-linux-gnu"
[ -n "${PORT_DEBUG:-}" ] && export GMLOADER_TRACE_VM=1

./gmloadernext.aarch64 -c gmloader.json &
game_pid=$!
printf '%s\n' "$game_pid" >"$REPORT/game.pid"
python3 ./memory-watch.py "$game_pid" &
memory_watch=$!
# exit shortcut: SELECT+START (GMLoader-Next has none)
./exit-watch "$game_pid" &
exit_watch=$!
wait "$game_pid"
result=$?
printf '%s\n' "$result" >"$REPORT/exit-code"
game_pid=
kill "$memory_watch" "$exit_watch" 2>/dev/null || true
wait "$memory_watch" "$exit_watch" 2>/dev/null || true
exit "$result"
