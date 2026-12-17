#!/bin/bash
set -u
PORT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
cd -- "$PORT_DIR" || exit 1
if [ "${DTR_DISPLAY_LOCK_HELD:-0}" != 1 ]; then exec 9>/tmp/ports-android-display-$(id -u).lock; flock -n 9 || exit 3; fi
exec >launch.log 2>&1
date -Is
REPORT=${DTR_REPORT:-$PWD/reports}
mkdir -p "$REPORT" reports home
# Low memory (e.g. R36S, ~1 GB): create a file called lowmem in this folder; delete (or rename) it to turn it off.
# Enables 16-bit textures in the loader (ST_TEXTURE_16BIT) and raises the session zram to 640 MB.
# It may change neither the memory used nor the image: measure before relying on it.
# If the file contains a number (e.g. 8388608), only textures of at least that size in bytes are converted
# (ST_TEXTURE_16BIT_MIN_BYTES): small UI/character atlases stay at 32 bits. Empty file = everything is converted.
if [ -f "$PORT_DIR/lowmem" ]; then
 export ST_TEXTURE_16BIT=1 DTR_ZRAM_MB=${DTR_ZRAM_MB:-640}
 lm=$(tr -dc '0-9' <"$PORT_DIR/lowmem" 2>/dev/null || true)
 [ -n "$lm" ] && export ST_TEXTURE_16BIT_MIN_BYTES=$lm
 echo "[port] low-memory mode (lowmem file, min_bytes=${lm:-default})"
fi
# Image diagnostics: create an empty file called shots in this folder. The loader writes reports/shots/shot_*.ppm
# (the frame the game draws, 1 every ~6 s at 30 fps, ~1 MB each). Delete the shots file and the reports/shots folder afterwards.
if [ -f "$PORT_DIR/shots" ]; then
 mkdir -p "$PORT_DIR/reports/shots"
 export ST_SCREENSHOT=1 ST_SCREENSHOT_EVERY=${ST_SCREENSHOT_EVERY:-180} ST_SHOT_DIR="$PORT_DIR/reports/shots"
 echo "[port] screenshots (shots file)"
fi
# Game that exceeds the device RAM: grows the system zram only during the session (MB; empty = leave alone)
if [ -n "@@ZRAM@@" ]; then export DTR_ZRAM_MB=${DTR_ZRAM_MB:-@@ZRAM@@}; fi
bash ./zram-session.sh start "$REPORT" || echo "[dtr] optional zram unavailable"
game_pid=
memory_watch=
finish(){
 result=$?; trap - EXIT
 if [[ -n $memory_watch ]];then kill "$memory_watch" 2>/dev/null || true;wait "$memory_watch" 2>/dev/null || true;fi
 if [[ -n $game_pid ]] && kill -0 "$game_pid" 2>/dev/null;then
  kill -TERM "$game_pid" 2>/dev/null || true
  for i in {1..10};do kill -0 "$game_pid" 2>/dev/null || break;sleep .2;done
  kill -KILL "$game_pid" 2>/dev/null || true;wait "$game_pid" 2>/dev/null || true
 fi
 bash ./zram-session.sh stop "$REPORT" || true
 if [[ -f $REPORT/gpu-directory ]];then
  gpu=$(cat "$REPORT/gpu-directory")
  if [[ $gpu =~ ^/dev/shm/dtr-gpu-[0-9]+$ && -d $gpu ]];then rm -rf "$gpu";fi
 fi
 exit "$result"
}
trap finish EXIT
trap 'exit 143' TERM INT

# First run (or new APK in the folder): extracts lib/ and assets/ from the user's APKs, showing progress on screen
TTY=/dev/tty1
sudo -n chmod 666 "$TTY" 2>/dev/null || true
[ -w "$TTY" ] || TTY=/dev/null
if ! python3 ./setup.py --check; then
 printf '\033c\n  @@NAME@@ - preparing the game from the APKs\n\n' >"$TTY"
 python3 -u ./setup.py 2>&1 | tee "$TTY"
 ok=${PIPESTATUS[0]}
 if [ "$ok" != 0 ]; then
  printf '\n  Could not prepare the game (details in @@SLUG@@/setup.log).\n  Returning to the menu in 15 s...\n' >"$TTY"
  sleep 15; printf '\033c' >"$TTY"; exit 7
 fi
 sleep 2; printf '\033c' >"$TTY"
fi
LOADER=$(python3 ./setup.py --loader)
for f in "$LOADER" runtime/ld-linux-aarch64.so.1 lib/libmain.so lib/libunity.so; do
 [ -e "$f" ] || { echo "[dtr] missing $f"; exit 7; }
done
# the adapter points Unity at the prepared APK (any name)
apk=$(python3 ./setup.py --apk)
[ -n "$apk" ] && export DTR_APK="$PORT_DIR/$apk" DTR_APK_ASSETS_DIR="$PORT_DIR"
echo "[dtr] APK: ${DTR_APK:-?}"

# Resolution: default = device screen (fb0/drm); R36S = 640x480, RG43V = 1024x768. Force: DTR_RES=800x600
if [ -z "${DTR_RES:-}" ]; then
 DTR_RES=$(tr ',' 'x' </sys/class/graphics/fb0/virtual_size 2>/dev/null || true)
 case "$DTR_RES" in [0-9]*x[0-9]*) ;; *) DTR_RES=1024x768;; esac
 # portrait panel (e.g. 720x1280): the game draws in landscape and the system SDL rotates
 if [ "${DTR_RES#*x}" -gt "${DTR_RES%x*}" ] 2>/dev/null; then DTR_RES=${DTR_RES#*x}x${DTR_RES%x*}; fi
fi
RES=$DTR_RES
echo "[dtr] resolution: $RES"
# Detailed JNI log (for debugging): DTR_VERBOSE=1
VERB=${DTR_VERBOSE:-0}
export SDL_GAMECONTROLLERCONFIG_FILE="$PORT_DIR/controls/gamecontrollerdb.txt"
export SDL_GAMECONTROLLER_USE_BUTTON_LABELS=0 MALLOC_ARENA_MAX=2
export SC_SCREEN_W=${RES%x*} SC_SCREEN_H=${RES#*x} SC_FPS=${SC_FPS:-0} SC_FRAMES=0 SC_WATCHDOG=180
export SC_VERBOSE=$VERB SC_LOGCAT=1 SC_JNILOG=$VERB SC_FACE_LAYOUT=${SC_FACE_LAYOUT:-firmware}
export HOME="$PWD/home" XDG_CONFIG_HOME="$PWD/home/.config" XDG_DATA_HOME="$PWD/home/.local/share"
export DTR_REPORT="$REPORT" DTR_NO_SEMFIX=1 DTR_NO_CURSOR=1 DTR_EXTRA_LIBS=""
# quiet IL2CPP tracing (only serves as a clock for the FPS limit); DTR_TRACE=1 enables full tracing (diagnostics)
[ -n "${DTR_TRACE:-}" ] || export DTR_ILQUIET=1
# Native libraries the game loads through P/Invoke (e.g. Burst) become loader modules.
export DTR_LOAD_LIBS="${DTR_LOAD_LIBS-@@LOAD_LIBS@@}"
# ST_* (unity6-gles3 loader) and SC_* (dtr-loader) variables are both exported; each loader reads its own
export ST_SCREEN_W=${RES%x*} ST_SCREEN_H=${RES#*x} ST_FRAMES=1000000 ST_STARTUP_TIMEOUT=180 ST_WATCHDOG=120
export ST_LOGCAT=1 ST_JNILOG=${ST_JNILOG:-0} ST_API_LEVEL=${ST_API_LEVEL:-25} ST_FPS=${ST_FPS:-@@FPS@@} ST_FRAME_US=${ST_FRAME_US:-@@FRAME_US@@}
# Default FPS 60: also the internal Unity limit (otherwise the game stays stuck at its own 30)
[ "$ST_FPS" = 60 ] && export SC_FPS=60 DTR_TARGET_FPS=60
# Neutralized void methods (e.g. services that do not exist here): Class::Method:nparams[,...]
if [ -n "@@NOOP@@" ]; then export DTR_NOOP="${DTR_NOOP-@@NOOP@@}"; fi
# Game that uses the new Input System and ignores the controller: the adapter reports the controller list to Android (see the adapter)
export DTR_INPUT_IDS=${DTR_INPUT_IDS:-@@INPUT_IDS@@}
# A and B swapped relative to what is expected (Nintendo-layout controller): the loader swaps the two face buttons
[ "@@SWAP_AB@@" = 1 ] && export ST_SWAP_AB=1
# Game that hangs on the 2nd launch with FormatException in bool.Parse: Parse does not throw and logs the text ([dtr/bool] log)
export DTR_BOOL_SAFE=${DTR_BOOL_SAFE:-@@BOOL_SAFE@@}
export ST_NATIVE_CONTROLS=1 ST_CURSOR=0 ST_CLICK_A=0 ST_SWIPE_MOVE=0 ST_GPVIRT=1 ST_PLAY_GAMES_OFFLINE=1
# Analog-stick cursor (game made for touch): create an empty file called cursor in this folder. The left stick moves a
# pointer and the A button taps the screen. Useful for menus when the game ignores the controller (see DTR_INPUT_IDS).
if [ -f "$PORT_DIR/cursor" ]; then export ST_CURSOR=1 ST_CLICK_A=1; echo "[port] analog-stick cursor (cursor file)"; fi
# 60 FPS (test): create an empty file called fps60 in this folder; delete it to go back to 30
if [ -f "$PORT_DIR/fps60" ]; then export ST_FPS=60 ST_FRAME_US=16666 SC_FPS=60 DTR_TARGET_FPS=60; echo "[port] 60 FPS mode (fps60 file)"; fi
if [ ! -f "$PORT_DIR/cutscenes" ]; then export DTR_NO_VIDEO_PLAY=1; fi
if [ -f "$PORT_DIR/pro" ]; then export DTR_PAD_NAME="Pro Controller" DTR_PAD_VID=057e DTR_PAD_PID=2009; echo "[port] controller: Pro Controller (pro file)"; fi

bash ./run-native.sh &
game_pid=$!
printf '%s\n' "$game_pid" >"$REPORT/game.pid"
python3 ./memory-watch.py "$game_pid" &
memory_watch=$!
wait "$game_pid"
result=$?
printf '%s\n' "$result" >"$REPORT/exit-code"
game_pid=
kill "$memory_watch" 2>/dev/null || true
wait "$memory_watch" 2>/dev/null || true
exit "$result"
