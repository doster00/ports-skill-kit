#!/bin/bash
# apkport-remote.sh: console side of the automatic cycle (apkport deploy/run/auto).
# Sent to /tmp each session; installs nothing. Usage: apkport-remote.sh <command> [args]
#   probe                         device, system, tools (one key=value line per item)
#   start <game-folder> <cmd>     opens the game detached (setsid), writes the PID to /tmp/apkport-run/pid
#   status                        alive=0|1, seconds, RSS, last log line
#   shot <name>                   captures the screen (kmsgrab): /tmp/apkport-run/<name>.png and .gray (64x36)
#   stop                          ends the game (TERM, then KILL) and gives the frontend back
#   collect <game-folder>         gathers logs, dmesg and memory into /tmp/apkport-run/collect.txt
set -u
R=/tmp/apkport-run
mkdir -p "$R"

as_root() { if [ "$(id -u)" = 0 ]; then "$@"; else sudo -n "$@"; fi; }

probe() {
	echo "model=$(cat /proc/device-tree/model 2>/dev/null | tr -d '\0')"
	echo "kernel=$(uname -r)"
	echo "arch=$(uname -m)"
	. /etc/os-release 2>/dev/null; echo "os=${PRETTY_NAME:-?}"
	[ -f /usr/share/plymouth/themes/text.plymouth ] && grep -o 'title=.*' /usr/share/plymouth/themes/text.plymouth | head -1 | sed 's/^/fw_/'
	echo "ram_mb=$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)"
	echo "armhf=$([ -e /lib/ld-linux-armhf.so.3 ] && echo 1 || echo 0)"
	echo "glibc=$(ldd --version 2>/dev/null | head -1 | grep -o '[0-9.]*$')"
	echo "ffmpeg=$(command -v ffmpeg >/dev/null && echo 1 || echo 0)"
	echo "python3=$(command -v python3 >/dev/null && echo 1 || echo 0)"
	echo "sudo=$(sudo -n true 2>/dev/null && echo 1 || echo 0)"
	echo "es=$(systemctl is-active emulationstation 2>/dev/null)"
	for d in /roms/ports /roms2/ports /storage/roms/ports /mnt/SDCARD/Roms/PORTS; do
		[ -d "$d" ] && { echo "ports_dir=$d"; break; }
	done
	echo "panel=$(cat /sys/class/drm/card*-DSI-*/modes 2>/dev/null | head -1)"
}

start() {
	local dir=$1; shift
	[ -d "$dir" ] || { echo "error=folder $dir does not exist"; exit 2; }
	rm -f "$R"/pid "$R"/start "$R"/*.png "$R"/*.gray "$R"/exit
	date +%s >"$R/start"
	# The new session leader writes its own PID: that way stop never hits the caller's session.
	cd "$dir" || exit 2
	setsid bash -c 'echo $$ >'"$R"'/pid; "$@"; echo $? >'"$R"'/exit' apkport-run "$@" </dev/null >"$R/stdout.log" 2>&1 &
	for _ in 1 2 3 4 5 6 7 8 9 10; do [ -s "$R/pid" ] && break; sleep 0.2; done
	echo "pid=$(cat "$R/pid" 2>/dev/null)"
}

game_sid() {
	local pid=$1 sid mine
	sid=$(ps -o sid= -p "$pid" 2>/dev/null | tr -d ' ')
	mine=$(ps -o sid= -p $$ 2>/dev/null | tr -d ' ')
	[ -n "$sid" ] && [ "$sid" != "$mine" ] && echo "$sid"
}

status() {
	local pid; pid=$(cat "$R/pid" 2>/dev/null)
	local alive=0
	[ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && alive=1
	echo "alive=$alive"
	echo "elapsed=$(( $(date +%s) - $(cat "$R/start" 2>/dev/null || date +%s) ))"
	[ -f "$R/exit" ] && echo "exit=$(cat "$R/exit")"
	# largest process of the session group (the game), for RSS
	local sid; sid=$( [ "$alive" = 1 ] && game_sid "$pid" )
	if [ -n "$sid" ]; then
		ps -e -o sid=,pid=,rss=,comm= 2>/dev/null | awk -v s="$sid" '$1==s' | sort -k3 -n | tail -1 |
			awk '{print "game_pid="$2; print "rss_mb="int($3/1024); print "game_comm="$4}'
	fi
	echo "mem_avail_mb=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"
}

shot() {
	local n=${1:-shot}
	command -v ffmpeg >/dev/null || { echo "shot=no-ffmpeg"; return; }
	as_root ffmpeg -loglevel error -y -f kmsgrab -i - -frames:v 1 -vf hwdownload,format=bgr0 "$R/$n.png" 2>"$R/$n.err" &&
	as_root ffmpeg -loglevel error -y -i "$R/$n.png" -vf scale=64:36,format=gray -f rawvideo "$R/$n.gray" 2>>"$R/$n.err"
	as_root chmod a+r "$R/$n.png" "$R/$n.gray" 2>/dev/null
	if [ -s "$R/$n.gray" ]; then echo "shot=$R/$n.png"; else echo "shot=failed $(head -c 200 "$R/$n.err" | tr '\n' ' ')"; fi
}

stop() {
	local pid; pid=$(cat "$R/pid" 2>/dev/null)
	local sid; sid=$( [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && game_sid "$pid" )
	if [ -n "$sid" ]; then
		local pids; pids=$(ps -e -o sid=,pid= | awk -v s="$sid" '$1==s{print $2}')
		[ -n "$pids" ] && as_root kill -TERM $pids 2>/dev/null
		for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
		pids=$(ps -e -o sid=,pid= | awk -v s="$sid" '$1==s{print $2}')
		[ -n "$pids" ] && as_root kill -KILL $pids 2>/dev/null
	fi
	# portgen's run-console.sh gives the frontend back in its trap; if it did not, do it here
	sleep 1
	systemctl is-active --quiet emulationstation 2>/dev/null || as_root systemctl start emulationstation 2>/dev/null
	echo "stopped=1"
}

collect() {
	local dir=${1:-.}
	{
		echo "=== status"; status
		for f in launch.log setup.log log.txt; do
			[ -f "$dir/$f" ] && { echo "=== $f (fim)"; tail -n 300 "$dir/$f"; }
		done
		local s; s=$(cat "$dir/latest-session" 2>/dev/null)
		if [ -n "$s" ] && [ -d "$s" ]; then
			echo "=== session $s"; ls -la "$s"
			for f in "$s"/*.log; do [ -f "$f" ] && { echo "=== $f (fim)"; tail -n 80 "$f"; }; done
		fi
		echo "=== stdout"; tail -n 80 "$R/stdout.log" 2>/dev/null
		echo "=== dmesg (fim)"; as_root dmesg 2>/dev/null | tail -n 60
	} >"$R/collect.txt" 2>&1
	echo "collect=$R/collect.txt"
}

cmd=${1:-}; shift || true
case "$cmd" in
	probe) probe ;;
	start) start "$@" ;;
	status) status ;;
	shot) shot "$@" ;;
	stop) stop ;;
	collect) collect "$@" ;;
	*) echo "usage: $0 probe|start|status|shot|stop|collect"; exit 2 ;;
esac
