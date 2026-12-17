#!/bin/bash
root=$(cd -- "$(dirname -- "$0")" && pwd -P)
report=${3:-}
[[ $report == "$root"/reports/session-* && $report != *..* ]] || exit 2
while kill -0 "$1" 2>/dev/null && tr '\0' '\n' < /proc/"$1"/cmdline 2>/dev/null | grep -Fxq "$2"; do sleep 2; done
[[ -f $report/complete ]] && exit 0
[[ $(cat "$root/latest-session" 2>/dev/null) == "$report" ]] || exit 0
pid=$(cat "$report/game.pid" 2>/dev/null || true)
if [[ $pid =~ ^[0-9]+$ && $(readlink "/proc/$pid/cwd") == "$root" ]] && tr '\0' '\n' <"/proc/$pid/cmdline" | grep -Eq '^\./(unity6-gles3|dtr-loader)$';then
 kill -TERM "$pid" 2>/dev/null || true
fi
exec 8>/tmp/ports-android-display-$(id -u).lock
if flock -w 5 8 && [[ -f "$report/frontend-stopped" ]];then sudo -n systemctl start emulationstation.service;fi
