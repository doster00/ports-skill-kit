#!/bin/bash
set -u
PORT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
cd -- "$PORT_DIR" || exit 1
if [ "${DTR_DISPLAY_LOCK_HELD:-0}" != 1 ]; then exec 9>/tmp/ports-android-display-$(id -u).lock; flock -n 9 || exit 3; fi
exec >launch.log 2>&1
date -Is
REPORT=${DTR_REPORT:-$PWD/reports}
mkdir -p "$REPORT" reports home save
bash ./zram-session.sh start "$REPORT" || echo "[port] zram opcional indisponivel"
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

# Primeira execucao (ou APK/OBB novo): junta o runner e os dados do jogo no game.port, mostrando o progresso na tela
TTY=/dev/tty1
sudo -n chmod 666 "$TTY" 2>/dev/null || true
[ -w "$TTY" ] || TTY=/dev/null
if ! python3 ./setup.py --check; then
 printf '\033c\n  @@NAME@@ - preparando o jogo a partir dos arquivos dele\n\n' >"$TTY"
 python3 -u ./setup.py 2>&1 | tee "$TTY"
 ok=${PIPESTATUS[0]}
 if [ "$ok" != 0 ]; then
  printf '\n  Nao foi possivel preparar o jogo (detalhes em @@SLUG@@/setup.log).\n  Voltando ao menu em 15 s...\n' >"$TTY"
  sleep 15; printf '\033c' >"$TTY"; exit 7
 fi
 sleep 2; printf '\033c' >"$TTY"
fi
for f in gmloadernext.aarch64 gmloader.json game.port; do
 [ -e "$f" ] || { echo "[port] faltando $f"; exit 7; }
done
chmod +x gmloadernext.aarch64 exit-watch 2>/dev/null || true
# exit-watch ja vai pronto (aarch64); se faltar, compila a partir do .c quando o aparelho tiver gcc
if [ ! -x exit-watch ] && command -v gcc >/dev/null; then gcc -O2 -o exit-watch exit-watch.c 2>/dev/null || true; fi

# Resolucao: a da tela do aparelho (fb0); painel vertical (ex.: 720x1280) => troca (o SDL do sistema gira a imagem).
# Forcar: PORT_RES=640x480. O runner do GameMaker informa ao jogo 1024x768 (4:3) se ninguem avisar: patch-yoyo.py grava a
# resolucao real numa copia do libyoyo.so (cache por resolucao em .runtime/) e a copia vai para lib/arm64-v8a/.
RES=${PORT_RES:-}
if [ -z "$RES" ]; then
 RES=$(tr ',' 'x' </sys/class/graphics/fb0/virtual_size 2>/dev/null || true)
 case "$RES" in [0-9]*x[0-9]*) ;; *) RES=1280x720;; esac
 if [ "${RES#*x}" -gt "${RES%x*}" ] 2>/dev/null; then RES=${RES#*x}x${RES%x*}; fi
fi
W=${RES%x*}; H=${RES#*x}
echo "[port] resolucao informada ao jogo: ${W}x${H}"
RT=".runtime/${W}x${H}"
if [ ! -f "$RT/arm64-v8a/libyoyo.so" ]; then
 python3 ./patch-yoyo.py game.port "$W" "$H" "$RT/arm64-v8a/libyoyo.so" || echo "[port] aviso: nao consegui ajustar o runner; usando o original (4:3)"
fi
# o loader prefere lib/arm64-v8a/libyoyo.so (pasta do port) ao runner do game.port; o cartao nao aceita link simbolico: copia
if [ -f "$RT/arm64-v8a/libyoyo.so" ]; then
 cmp -s "$RT/arm64-v8a/libyoyo.so" lib/arm64-v8a/libyoyo.so || cp "$RT/arm64-v8a/libyoyo.so" lib/arm64-v8a/libyoyo.so
else
 rm -f lib/arm64-v8a/libyoyo.so
fi

# Mali do FIRMWARE (casa com o kernel): pasta temporaria com links para as bibliotecas EGL/GLES
unset LD_PRELOAD
SOC=$(tr '\0' ' ' </proc/device-tree/compatible 2>/dev/null || true)
echo "[port] SoC: ${SOC:-desconhecido}"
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
[ -n "$MALI" ] && [ -e "$MALI" ] || { echo "[port] Mali do firmware nao encontrado em $L"; exit 5; }
REAL=$(readlink -f "$MALI")
echo "[port] Mali do firmware: $REAL"
gpu="/dev/shm/port-gpu-$$"
mkdir -m 700 "$gpu"
for name in libMali.so libmali.so libEGL.so libEGL.so.1 libGLESv2.so libGLESv2.so.2 libGLESv1_CM.so.1 libgbm.so libgbm.so.1 libmali-bifrost-g31-rxp0-gbm.so;do ln -s "$REAL" "$gpu/$name";done
printf '%s\n' "$gpu" >"$REPORT/gpu-directory"

export SDL_VIDEO_EGL_DRIVER="$REAL" SDL_VIDEO_GL_DRIVER="$REAL" SDL_VIDEODRIVER=kmsdrm SDL_AUDIODRIVER=alsa
export SDL_GAMECONTROLLERCONFIG_FILE="$PORT_DIR/controls/gamecontrollerdb.txt"
# controle embutido que nao esta no banco (outro aparelho): mesmo layout do RG52mini; o que o sistema ja exporta fica
PADMAP=$(python3 ./padmap.py controls/gamecontrollerdb.txt 2>/dev/null || true)
if [ -n "$PADMAP" ]; then
 echo "[port] controle fora do banco, usando o layout padrao: ${PADMAP%%,*}"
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
# atalho de saida: SELECT+START (o GMLoader-Next nao tem um)
./exit-watch "$game_pid" &
exit_watch=$!
wait "$game_pid"
result=$?
printf '%s\n' "$result" >"$REPORT/exit-code"
game_pid=
kill "$memory_watch" "$exit_watch" 2>/dev/null || true
wait "$memory_watch" "$exit_watch" 2>/dev/null || true
exit "$result"
