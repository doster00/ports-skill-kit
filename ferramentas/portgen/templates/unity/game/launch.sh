#!/bin/bash
set -u
PORT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
cd -- "$PORT_DIR" || exit 1
if [ "${DTR_DISPLAY_LOCK_HELD:-0}" != 1 ]; then exec 9>/tmp/ports-android-display-$(id -u).lock; flock -n 9 || exit 3; fi
exec >launch.log 2>&1
date -Is
REPORT=${DTR_REPORT:-$PWD/reports}
mkdir -p "$REPORT" reports home
# Pouca memoria (ex.: R36S, ~1 GB): crie um arquivo chamado lowmem nesta pasta; apague (ou renomeie) para desligar.
# Liga texturas de 16 bits no loader (ST_TEXTURE_16BIT) e aumenta o zram da sessao para 640 MB.
# Pode nao mudar a memoria usada nem a imagem: meca antes de contar com isso.
# Se o arquivo tiver um numero (ex.: 8388608), so texturas com pelo menos esse tamanho em bytes sao convertidas
# (ST_TEXTURE_16BIT_MIN_BYTES): atlas pequenos de UI/personagens ficam em 32 bits. Arquivo vazio = tudo converte.
if [ -f "$PORT_DIR/lowmem" ]; then
 export ST_TEXTURE_16BIT=1 DTR_ZRAM_MB=${DTR_ZRAM_MB:-640}
 lm=$(tr -dc '0-9' <"$PORT_DIR/lowmem" 2>/dev/null || true)
 [ -n "$lm" ] && export ST_TEXTURE_16BIT_MIN_BYTES=$lm
 echo "[port] modo pouca memoria (arquivo lowmem, min_bytes=${lm:-padrao})"
fi
# Diagnostico de imagem: crie um arquivo vazio chamado shots nesta pasta. O loader grava reports/shots/shot_*.ppm
# (o quadro que o jogo desenha, 1 a cada ~6 s a 30 fps, ~1 MB cada). Apague o arquivo shots e a pasta reports/shots depois.
if [ -f "$PORT_DIR/shots" ]; then
 mkdir -p "$PORT_DIR/reports/shots"
 export ST_SCREENSHOT=1 ST_SCREENSHOT_EVERY=${ST_SCREENSHOT_EVERY:-180} ST_SHOT_DIR="$PORT_DIR/reports/shots"
 echo "[port] capturas de tela (arquivo shots)"
fi
# Jogo que passa da RAM do aparelho: amplia o zram do sistema so durante a sessao (MB; vazio = nao mexe)
if [ -n "@@ZRAM@@" ]; then export DTR_ZRAM_MB=${DTR_ZRAM_MB:-@@ZRAM@@}; fi
bash ./zram-session.sh start "$REPORT" || echo "[dtr] zram opcional indisponivel"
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

# Primeira execucao (ou APK novo na pasta): extrai lib/ e assets/ dos APKs do usuario, mostrando o progresso na tela
TTY=/dev/tty1
sudo -n chmod 666 "$TTY" 2>/dev/null || true
[ -w "$TTY" ] || TTY=/dev/null
if ! python3 ./setup.py --check; then
 printf '\033c\n  @@NAME@@ - preparando o jogo a partir dos APKs\n\n' >"$TTY"
 python3 -u ./setup.py 2>&1 | tee "$TTY"
 ok=${PIPESTATUS[0]}
 if [ "$ok" != 0 ]; then
  printf '\n  Nao foi possivel preparar o jogo (detalhes em @@SLUG@@/setup.log).\n  Voltando ao menu em 15 s...\n' >"$TTY"
  sleep 15; printf '\033c' >"$TTY"; exit 7
 fi
 sleep 2; printf '\033c' >"$TTY"
fi
LOADER=$(python3 ./setup.py --loader)
for f in "$LOADER" runtime/ld-linux-aarch64.so.1 lib/libmain.so lib/libunity.so; do
 [ -e "$f" ] || { echo "[dtr] faltando $f"; exit 7; }
done
# o adaptador aponta o Unity para o APK preparado (qualquer nome)
apk=$(python3 ./setup.py --apk)
[ -n "$apk" ] && export DTR_APK="$PORT_DIR/$apk" DTR_APK_ASSETS_DIR="$PORT_DIR"
echo "[dtr] APK: ${DTR_APK:-?}"

# Resolucao: padrao = tela do aparelho (fb0/drm); R36S = 640x480, RG43V = 1024x768. Forcar: DTR_RES=800x600
if [ -z "${DTR_RES:-}" ]; then
 DTR_RES=$(tr ',' 'x' </sys/class/graphics/fb0/virtual_size 2>/dev/null || true)
 case "$DTR_RES" in [0-9]*x[0-9]*) ;; *) DTR_RES=1024x768;; esac
 # painel vertical (ex.: 720x1280): o jogo desenha em paisagem e o SDL do sistema gira
 if [ "${DTR_RES#*x}" -gt "${DTR_RES%x*}" ] 2>/dev/null; then DTR_RES=${DTR_RES#*x}x${DTR_RES%x*}; fi
fi
RES=$DTR_RES
echo "[dtr] resolucao: $RES"
# Log detalhado de JNI (para depurar): DTR_VERBOSE=1
VERB=${DTR_VERBOSE:-0}
export SDL_GAMECONTROLLERCONFIG_FILE="$PORT_DIR/controls/gamecontrollerdb.txt"
export SDL_GAMECONTROLLER_USE_BUTTON_LABELS=0 MALLOC_ARENA_MAX=2
export SC_SCREEN_W=${RES%x*} SC_SCREEN_H=${RES#*x} SC_FPS=${SC_FPS:-0} SC_FRAMES=0 SC_WATCHDOG=180
export SC_VERBOSE=$VERB SC_LOGCAT=1 SC_JNILOG=$VERB SC_FACE_LAYOUT=${SC_FACE_LAYOUT:-firmware}
export HOME="$PWD/home" XDG_CONFIG_HOME="$PWD/home/.config" XDG_DATA_HOME="$PWD/home/.local/share"
export DTR_REPORT="$REPORT" DTR_NO_SEMFIX=1 DTR_NO_CURSOR=1 DTR_EXTRA_LIBS=""
# rastreio silencioso do IL2CPP (so serve de relogio para o limite de FPS); DTR_TRACE=1 liga o rastreio completo (diagnostico)
[ -n "${DTR_TRACE:-}" ] || export DTR_ILQUIET=1
# Bibliotecas nativas que o jogo carrega por P/Invoke (ex.: Burst) viram modulos do loader.
export DTR_LOAD_LIBS="${DTR_LOAD_LIBS-@@LOAD_LIBS@@}"
# variaveis ST_* (loader unity6-gles3) e SC_* (dtr-loader) ficam as duas exportadas; cada loader le as suas
export ST_SCREEN_W=${RES%x*} ST_SCREEN_H=${RES#*x} ST_FRAMES=1000000 ST_STARTUP_TIMEOUT=180 ST_WATCHDOG=120
export ST_LOGCAT=1 ST_JNILOG=${ST_JNILOG:-0} ST_API_LEVEL=${ST_API_LEVEL:-25} ST_FPS=${ST_FPS:-@@FPS@@} ST_FRAME_US=${ST_FRAME_US:-@@FRAME_US@@}
# FPS padrao 60: tambem o limite interno do Unity (senao o jogo continua preso nos 30 dele)
[ "$ST_FPS" = 60 ] && export SC_FPS=60 DTR_TARGET_FPS=60
# Metodos void neutralizados (ex.: compras do Google Play, que nao existem aqui): Classe::Metodo:nparams[,...]
if [ -n "@@NOOP@@" ]; then export DTR_NOOP="${DTR_NOOP-@@NOOP@@}"; fi
# Jogo que usa o Input System novo e nao reage ao controle: o adaptador informa a lista de controles ao Android (ver o adaptador)
export DTR_INPUT_IDS=${DTR_INPUT_IDS:-@@INPUT_IDS@@}
# A e B trocados em relacao ao esperado (controle de layout Nintendo): o loader troca os dois botoes de face
[ "@@SWAP_AB@@" = 1 ] && export ST_SWAP_AB=1
# Jogo que trava na 2a abertura com FormatException em bool.Parse: Parse nao lanca excecao e registra o texto (log [dtr/bool])
export DTR_BOOL_SAFE=${DTR_BOOL_SAFE:-@@BOOL_SAFE@@}
export ST_NATIVE_CONTROLS=1 ST_CURSOR=0 ST_CLICK_A=0 ST_SWIPE_MOVE=0 ST_GPVIRT=1 ST_PLAY_GAMES_OFFLINE=1
# Cursor por analogico (jogo feito para toque): crie um arquivo vazio chamado cursor nesta pasta. O analogico esquerdo move um
# ponteiro e o botao A toca na tela. Serve para menus quando o jogo nao reage ao controle (ver DTR_INPUT_IDS).
if [ -f "$PORT_DIR/cursor" ]; then export ST_CURSOR=1 ST_CLICK_A=1; echo "[port] cursor por analogico (arquivo cursor)"; fi
# 60 FPS (teste): crie um arquivo vazio chamado fps60 nesta pasta; apague-o para voltar a 30
if [ -f "$PORT_DIR/fps60" ]; then export ST_FPS=60 ST_FRAME_US=16666 SC_FPS=60 DTR_TARGET_FPS=60; echo "[port] modo 60 FPS (arquivo fps60)"; fi
if [ ! -f "$PORT_DIR/cutscenes" ]; then export DTR_NO_VIDEO_PLAY=1; fi
if [ -f "$PORT_DIR/pro" ]; then export DTR_PAD_NAME="Pro Controller" DTR_PAD_VID=057e DTR_PAD_PID=2009; echo "[port] controle: Pro Controller (arquivo pro)"; fi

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
