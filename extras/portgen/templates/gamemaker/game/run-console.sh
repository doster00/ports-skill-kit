#!/bin/bash
set -u
cd -- "$(dirname -- "$0")" || exit 1
exec 9>/tmp/ports-android-display-$(id -u).lock
flock -w 10 9 || exit 3
report="$PWD/reports/session-$(date -u +%Y%m%d-%H%M%S)-$$"
mkdir -p "$report" || exit 4
printf '%s\n' "$report" >latest-session
export DTR_REPORT="$report"
restore() {
 if [[ -f "$report/frontend-stopped" ]];then sudo -n systemctl start emulationstation.service;fi
 printf 'complete\n' >"$report/complete"
}
trap restore EXIT
trap 'exit 143' TERM INT
nohup setsid bash ./recover.sh "$$" "$PWD/run-console.sh" "$report" >"$report/recovery.log" 2>&1 </dev/null 9>&- &
backup="$PWD/../.backups/@@SLUG@@-$(date -u +%Y%m%d-%H%M%S)"
mkdir -p "$backup" || exit 4
python3 ./backup-saves.py "$backup" >"$report/backup.log" || exit 4
if [[ ${1:-0} != 1 ]] && systemctl is-active --quiet emulationstation.service;then
 sudo -n systemctl stop emulationstation.service || exit 4
 touch "$report/frontend-stopped"
else
 printf 'Frontend retained for return to Ports\n' >"$report/frontend-kept"
fi
export DTR_DISPLAY_LOCK_HELD=1
bash ./launch.sh
