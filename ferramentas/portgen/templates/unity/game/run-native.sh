#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
unset LD_PRELOAD LD_LIBRARY_PATH
# Usa o Mali do FIRMWARE (casa com o kernel). Nao usa Mali embutido.
# Escolha automatica por SoC: rk3562 (RG43V) = G52 ; rk3326 (R36S) = G31. Forcar: DTR_MALI=/caminho
SOC=$(tr '\0' ' ' </proc/device-tree/compatible 2>/dev/null || true)
echo "[dtr] SoC: ${SOC:-desconhecido}"
case "$SOC" in *rk3326*|*px30*) PREF='g31';; *rk3562*) PREF='g52';; *) PREF='';; esac
L=/usr/lib/aarch64-linux-gnu
MALI=${DTR_MALI:-}
if [ -z "$MALI" ] && [ -n "$PREF" ]; then
 MALI=$(ls "$L"/libmali-bifrost-"$PREF"-*.so 2>/dev/null | grep -v gbm | head -1 || true)
 # R36S/ArkOS (rk3326): muitas vezes so existe a variante "gbm" (ex.: libmali-bifrost-g31-rxp0-gbm.so)
 [ -n "$MALI" ] || MALI=$(ls "$L"/libmali-bifrost-"$PREF"-*.so 2>/dev/null | head -1 || true)
fi
[ -n "$MALI" ] || MALI=$L/libMali.so
[ -e "$MALI" ] || MALI=$L/libmali.so.1
[ -e "$MALI" ] || MALI=$(ls "$L"/libmali*.so* 2>/dev/null | head -1 || true)
[ -n "$MALI" ] && [ -e "$MALI" ] || { echo "[dtr] Mali do firmware nao encontrado em $L"; ls "$L" | grep -i mali; exit 5; }
REAL=$(readlink -f "$MALI")
echo "[dtr] Mali do firmware: $REAL"
gpu="/dev/shm/dtr-gpu-$$"
mkdir -m 700 "$gpu"
names='libMali.so libmali.so libEGL.so libEGL.so.1 libGLESv2.so libGLESv2.so.2 libGLESv1_CM.so.1 libgbm.so libgbm.so.1 libmali-bifrost-g31-rxp0-gbm.so'
for name in $names;do ln -s "$REAL" "$gpu/$name";done
printf '%s\n' "$gpu" >"${DTR_REPORT:-$PWD/reports}/gpu-directory"
export SDL_VIDEO_EGL_DRIVER="$REAL" SDL_VIDEO_GL_DRIVER="$REAL"
export ALSA_CONFIG_DIR="$PWD/runtime/share/alsa" ALSA_CONFIG_PATH="$PWD/runtime/share/alsa/alsa.conf"
export ALSA_PLUGIN_DIR="$PWD/runtime/lib/alsa-lib" SDL_AUDIODRIVER=alsa SDL_VIDEODRIVER=kmsdrm
# painel vertical (ex.: RG552mini 720x1280)? => libs do sistema (SDL do sistema gira a imagem)
# loader escolhido pelo setup.py conforme a versao da Unity do APK (unity6-gles3 para 2022+, dtr-loader para as mais antigas)
LOADER=./$(python3 ./setup.py --loader 2>/dev/null || echo dtr-loader)
# adaptador (carrega FMOD como modulo do loader); DTR_NO_ADAPTER=1 desliga
PRE=; [ -f "$PWD/libdtr-adapter.so" ] && [ "${DTR_NO_ADAPTER:-0}" != 1 ] && PRE="--preload $PWD/libdtr-adapter.so"
SYS=${PORT_SYSTEM_LIBS:-auto}
if [ "$SYS" = auto ]; then
 SYS=0
 sz=$(tr ',' ' ' </sys/class/graphics/fb0/virtual_size 2>/dev/null || true)
 set -- $sz
 if [ "${1:-0}" -gt 0 ] 2>/dev/null && [ "${2:-0}" -gt "${1:-0}" ] 2>/dev/null; then SYS=1; fi
fi
if [ "$SYS" = 1 ]; then
 echo "[port] painel vertical: usando glibc/SDL2/ALSA do sistema"
 unset ALSA_CONFIG_DIR ALSA_CONFIG_PATH ALSA_PLUGIN_DIR
 exec /lib/ld-linux-aarch64.so.1 --library-path "$gpu:/usr/lib/aarch64-linux-gnu" $PRE $LOADER "$PWD"
fi
exec ./runtime/ld-linux-aarch64.so.1 --library-path "$gpu:$PWD/runtime/lib" $PRE $LOADER "$PWD"
