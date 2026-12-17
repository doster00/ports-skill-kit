#!/bin/bash
# apkport-env.sh: console probe and conf/apkport.ini reader. Sourced by the launcher.
# Standalone:  bash tools/apkport-env.sh --probe   (prints KEY=value)  |  --json

cfg() {  # cfg <section> <key> <default>
  local v
  v=$(awk -v s="[$1]" -v k="$2" '
    /^[ \t]*[#;]/ { next }
    /^[ \t]*\[/   { cur=$0; gsub(/[ \t\r]/, "", cur); next }
    cur == s {
      p = index($0, "="); if (!p) next
      key = substr($0, 1, p - 1); gsub(/[ \t]/, "", key)
      if (key == k) { v = substr($0, p + 1); sub(/[ \t]*[#;].*$/, "", v); gsub(/^[ \t]+|[ \t\r]+$/, "", v); print v; exit }
    }' "${APKPORT_INI:-/nonexistent}" 2>/dev/null)
  if [ -n "$v" ]; then echo "$v"; else echo "$3"; fi
}

apkport_probe() {
  # SoC from the device tree (rk3326 / rk3562 / rk3566 ...)
  APKPORT_SOC=""
  if [ -r /proc/device-tree/compatible ]; then
    APKPORT_SOC=$(tr '\0' '\n' < /proc/device-tree/compatible | grep -o 'rk3[0-9][0-9]*[a-z]*' | head -1)
    [ -z "$APKPORT_SOC" ] && APKPORT_SOC=$(tr '\0' '\n' < /proc/device-tree/compatible | tail -1)
  fi
  APKPORT_SOC=${APKPORT_SOC:-unknown}

  # physical panel: first mode of the connected DRM connector; otherwise the framebuffer
  APKPORT_PHYS=""
  local c
  for c in /sys/class/drm/card*-*; do
    [ "$(cat "$c/status" 2>/dev/null)" = connected ] || continue
    APKPORT_PHYS=$(head -1 "$c/modes" 2>/dev/null | grep -o '^[0-9]*x[0-9]*')
    [ -n "$APKPORT_PHYS" ] && break
  done
  if [ -z "$APKPORT_PHYS" ] && [ -r /sys/class/graphics/fb0/virtual_size ]; then
    APKPORT_PHYS=$(tr ',' 'x' < /sys/class/graphics/fb0/virtual_size)
  fi
  APKPORT_PHYS=${APKPORT_PHYS:-${DISPLAY_WIDTH:-640}x${DISPLAY_HEIGHT:-480}}
  local pw=${APKPORT_PHYS%x*} ph=${APKPORT_PHYS#*x}

  # logical panel (as the game should see it): what PortMaster reports, otherwise the physical one in landscape
  APKPORT_PANEL_W=${DISPLAY_WIDTH:-$pw}
  APKPORT_PANEL_H=${DISPLAY_HEIGHT:-$ph}
  APKPORT_PHYS_PORTRAIT=0
  [ "$ph" -gt "$pw" ] 2>/dev/null && APKPORT_PHYS_PORTRAIT=1

  # 32-bit userland
  APKPORT_ARMHF=0
  [ -e /lib/ld-linux-armhf.so.3 ] && APKPORT_ARMHF=1

  # firmware Mali (the largest real libmali*.so, not a link)
  APKPORT_MALI=""; APKPORT_MALI32=""
  local d f best=0 sz
  for d in /usr/lib/aarch64-linux-gnu /usr/lib64 /usr/lib /usr/local/lib/aarch64-linux-gnu /usr/local/lib; do
    for f in "$d"/libmali*.so* "$d"/libMali*.so*; do
      [ -f "$f" ] && [ ! -L "$f" ] || continue
      [ "$(od -An -tu1 -j4 -N1 "$f" 2>/dev/null | tr -d ' ')" = 2 ] || continue
      sz=$(stat -c %s "$f" 2>/dev/null || echo 0)
      [ "$sz" -gt "$best" ] && best=$sz && APKPORT_MALI=$f
    done
  done
  best=0
  for d in /usr/lib/arm-linux-gnueabihf /usr/lib32 /lib32 /usr/local/lib/arm-linux-gnueabihf; do
    for f in "$d"/libmali*.so* "$d"/libMali*.so*; do
      [ -f "$f" ] && [ ! -L "$f" ] || continue
      sz=$(stat -c %s "$f" 2>/dev/null || echo 0)
      [ "$sz" -gt "$best" ] && best=$sz && APKPORT_MALI32=$f
    done
  done

  # for tests/debugging: force what the probe measured
  [ -n "$APKPORT_FORCE_MALI" ] && APKPORT_MALI=$APKPORT_FORCE_MALI
  if [ -n "$APKPORT_FORCE_PHYS" ]; then
    APKPORT_PHYS=$APKPORT_FORCE_PHYS; APKPORT_PHYS_PORTRAIT=0
    [ "${APKPORT_PHYS#*x}" -gt "${APKPORT_PHYS%x*}" ] && APKPORT_PHYS_PORTRAIT=1
  fi
  [ -n "$APKPORT_FORCE_SOC" ] && APKPORT_SOC=$APKPORT_FORCE_SOC

  APKPORT_RAM_MB=$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null)
  APKPORT_GLIBC=$(getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}')
  APKPORT_GLIBC=${APKPORT_GLIBC:-?}
  export APKPORT_SOC APKPORT_PHYS APKPORT_PANEL_W APKPORT_PANEL_H APKPORT_PHYS_PORTRAIT \
         APKPORT_ARMHF APKPORT_MALI APKPORT_MALI32 APKPORT_RAM_MB APKPORT_GLIBC
}

apkport_load_config() {
  local w h s rot
  w=$(cfg render width auto); h=$(cfg render height auto); s=$(cfg render scale 1.0)
  rot=$(cfg display rotate auto)
  APKPORT_ASPECT=$(cfg render aspect auto)
  APKPORT_FPS=$(cfg render fps auto)
  APKPORT_QUALITY=$(cfg quality level auto)
  APKPORT_TEXTURE_SCALE=$(cfg quality texture_scale 1)
  APKPORT_MALI_MODE=$(cfg display mali firmware)
  APKPORT_SYSTEM_LIBS=$(cfg display system_libs auto)

  # portrait panel with a landscape game: the system (firmware) SDL is the one that knows how to rotate
  APKPORT_ROTATED=0
  case "$rot" in
    auto) [ "$APKPORT_PHYS_PORTRAIT" = 1 ] && APKPORT_ROTATED=1 ;;
    90|270) APKPORT_ROTATED=1 ;;
  esac
  if [ "$APKPORT_ROTATED" = 1 ]; then
    [ "$APKPORT_SYSTEM_LIBS" = auto ] && APKPORT_SYSTEM_LIBS=1
    if [ "$APKPORT_PANEL_H" -gt "$APKPORT_PANEL_W" ]; then
      local t=$APKPORT_PANEL_W; APKPORT_PANEL_W=$APKPORT_PANEL_H; APKPORT_PANEL_H=$t
    fi
  fi
  [ "$APKPORT_SYSTEM_LIBS" = auto ] && APKPORT_SYSTEM_LIBS=0

  # automatic quality by RAM / SoC
  if [ "$APKPORT_QUALITY" = auto ]; then
    if [ "${APKPORT_RAM_MB:-2048}" -le 1100 ] || [ "$APKPORT_SOC" = rk3326 ]; then APKPORT_QUALITY=low
    elif [ "${APKPORT_RAM_MB:-2048}" -le 2100 ]; then APKPORT_QUALITY=medium
    else APKPORT_QUALITY=high; fi
  fi

  [ "$w" = auto ] && w=$APKPORT_PANEL_W
  [ "$h" = auto ] && h=$APKPORT_PANEL_H
  # scale -> even size, at least 1/4 of the panel
  set -- $(awk -v w="$w" -v h="$h" -v s="$s" 'BEGIN {
    if (s + 0 <= 0) s = 1; if (s > 1) s = 1; if (s < 0.25) s = 0.25
    rw = int(w * s / 2 + 0.5) * 2; rh = int(h * s / 2 + 0.5) * 2
    printf "%d %d %.2f", rw, rh, s }')
  APKPORT_RENDER_W=$1; APKPORT_RENDER_H=$2; APKPORT_RENDER_SCALE=$3
  export APKPORT_RENDER_W APKPORT_RENDER_H APKPORT_RENDER_SCALE APKPORT_ASPECT APKPORT_FPS \
         APKPORT_QUALITY APKPORT_TEXTURE_SCALE APKPORT_MALI_MODE APKPORT_SYSTEM_LIBS APKPORT_ROTATED \
         APKPORT_PANEL_W APKPORT_PANEL_H
}

# Builds the effective libs folder in tmpfs (the exFAT card does not support links):
#  - the port's libs/, minus what must come from the system;
#  - the bundled libMali replaced by the firmware Mali (display.mali=firmware);
#  - bundled glibc/SDL2/ALSA hidden when display.system_libs=1 (portrait panel).
apkport_libs() {
  APKPORT_LIBDIR="/tmp/apkport.@@PORTNAME@@.$$"
  rm -rf "$APKPORT_LIBDIR"; mkdir -p "$APKPORT_LIBDIR" || return 0
  local f b src swapped=0 hidden=""
  for src in "$GAMEDIR/libs" "$GAMEDIR/libs.${DEVICE_ARCH:-aarch64}"; do
    [ -d "$src" ] || continue
    for f in "$src"/*; do
      [ -f "$f" ] || continue
      b=$(basename "$f")
      case "$b" in
        libMali.so*|libmali.so*|libmali-*.so*)
          if [ "$APKPORT_MALI_MODE" = firmware ] && [ -n "$APKPORT_MALI" ]; then
            ln -sf "$APKPORT_MALI" "$APKPORT_LIBDIR/$b"; swapped=1; continue
          fi ;;
        libEGL.so*|libGLESv1_CM.so*|libGLESv2.so*|libGLESv3.so*|libgbm.so*)
          if [ "$APKPORT_MALI_MODE" = firmware ] && [ -n "$APKPORT_MALI" ]; then hidden="$hidden $b"; continue; fi ;;
        libc.so.6|libm.so.6|libdl.so.2|libpthread.so.0|librt.so.1|ld-linux-*.so*|libSDL2*.so*|libasound.so*)
          if [ "$APKPORT_SYSTEM_LIBS" = 1 ]; then hidden="$hidden $b"; continue; fi ;;
      esac
      ln -sf "$f" "$APKPORT_LIBDIR/$b"
    done
  done
  [ "$swapped" = 1 ] && echo "[apkport] bundled libMali replaced by $APKPORT_MALI"
  [ -n "$hidden" ] && echo "[apkport] using the system ones instead of the bundled:$hidden"
  export LD_LIBRARY_PATH="$APKPORT_LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  export APKPORT_LIBDIR
}

apkport_cleanup() { [ -n "$APKPORT_LIBDIR" ] && rm -rf "$APKPORT_LIBDIR"; }

case "${1:-}" in
  --probe|--json)
    APKPORT_INI=${APKPORT_INI:-$(cd "$(dirname "$0")/.." 2>/dev/null && pwd)/conf/apkport.ini}
    apkport_probe; apkport_load_config
    if [ "$1" = --json ]; then
      printf '{"soc":"%s","physical":"%s","panel":"%sx%s","rotated":%s,"armhf":%s,"mali":"%s","mali32":"%s","ram_mb":%s,"glibc":"%s","render":"%sx%s","scale":%s,"fps":"%s","quality":"%s","texture_scale":%s}\n' \
        "$APKPORT_SOC" "$APKPORT_PHYS" "$APKPORT_PANEL_W" "$APKPORT_PANEL_H" "$APKPORT_ROTATED" "$APKPORT_ARMHF" \
        "$APKPORT_MALI" "$APKPORT_MALI32" "${APKPORT_RAM_MB:-0}" "$APKPORT_GLIBC" "$APKPORT_RENDER_W" "$APKPORT_RENDER_H" \
        "$APKPORT_RENDER_SCALE" "$APKPORT_FPS" "$APKPORT_QUALITY" "$APKPORT_TEXTURE_SCALE"
    else
      env | grep '^APKPORT_' | sort
    fi ;;
esac
