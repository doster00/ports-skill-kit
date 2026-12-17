#!/bin/bash
# Compressed swap (zram) only during the session. Optional: if anything fails, the game runs anyway.
# Usage: zram-session.sh start|stop [report-folder]
# Without DTR_ZRAM_MB: creates 512 MB only if the device has no large swap.
# With DTR_ZRAM_MB=N (e.g. 900): GROWS the zram0 the system already has to N MB during the session (and restores the original size on
# exit). zram compresses ~3:1, so N MB of swap costs ~N/3 of RAM. If there is no zram0, creates a new one.
set -u
# swapon/swapoff/mkswap/zramctl live in /usr/sbin, which is not in the user PATH (and sudo searches the user PATH)
export PATH="$PATH:/usr/sbin:/sbin"
mode=${1:-}; rep=${2:-.}; req=${DTR_ZRAM_MB:-}; mb=${req:-512}
state="$rep/zram-device"; orig="$rep/zram-orig"
z=/sys/block/zram0
set_zram() {   # $1 = size (e.g. 900M)  $2 = algorithm (optional)
  sudo -n swapoff /dev/zram0 2>/dev/null || return 1
  echo 1 | sudo -n tee $z/reset >/dev/null || return 1
  [ -n "${2:-}" ] && echo "$2" | sudo -n tee $z/comp_algorithm >/dev/null 2>&1
  echo "$1" | sudo -n tee $z/disksize >/dev/null || return 1
  sudo -n mkswap /dev/zram0 >/dev/null 2>&1 && sudo -n swapon -p 5 /dev/zram0 2>/dev/null
}
case "$mode" in
 start)
  [ "${DTR_NO_ZRAM:-0}" = 1 ] && exit 0
  if [ -n "$req" ] && [ -e $z/disksize ] && grep -q '^/dev/zram0' /proc/swaps; then
   size=$(cat $z/disksize); algo=$(sed -n 's/.*\[\([^]]*\)\].*/\1/p' $z/comp_algorithm 2>/dev/null)
   if [ "$size" -ge $((mb * 1048576)) ]; then echo "[zram] zram0 already has $((size / 1048576))M"; exit 0; fi
   echo "$size $algo" >"$orig"
   if set_zram "${mb}M" "$algo"; then echo "[zram] zram0 grown from $((size / 1048576))M to ${mb}M (${algo:-default algorithm})"; exit 0; fi
   set_zram "$size" "$algo" || echo "[zram] ERROR: could not restore the original zram0"
   rm -f "$orig"; echo "[zram] failed to grow zram0"; exit 1
  fi
  if [ -z "$req" ] && awk 'NR>1{s+=$3}END{exit !(s>262144)}' /proc/swaps; then echo "[zram] swap already exists: nothing to do"; exit 0; fi
  sudo -n modprobe zram 2>/dev/null || true
  dev=$(sudo -n zramctl --find --size "${mb}M" --algorithm lz4 2>/dev/null || sudo -n zramctl --find --size "${mb}M" 2>/dev/null) || { echo "[zram] unavailable"; exit 1; }
  sudo -n mkswap "$dev" >/dev/null 2>&1 && sudo -n swapon -p 100 "$dev" 2>/dev/null || { sudo -n zramctl --reset "$dev" 2>/dev/null; echo "[zram] failed to enable"; exit 1; }
  echo "$dev" >"$state"; echo "[zram] $dev ${mb}M active" ;;
 stop)
  if [ -f "$orig" ]; then
   read -r size algo <"$orig"
   if set_zram "$size" "$algo"; then echo "[zram] zram0 restored to $((size / 1048576))M"; rm -f "$orig"; else echo "[zram] ERROR: could not restore zram0"; fi
   exit 0
  fi
  [ -f "$state" ] || exit 0
  dev=$(cat "$state"); sudo -n swapoff "$dev" 2>/dev/null; sudo -n zramctl --reset "$dev" 2>/dev/null; rm -f "$state"; echo "[zram] $dev removed" ;;
 *) echo "usage: $0 start|stop [folder]"; exit 2 ;;
esac
