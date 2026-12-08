"""Observe the active game and request graceful exit under sustained critical pressure."""
from pathlib import Path
import os,signal,sys,time
pid=int(sys.argv[1]);root=Path('/proc')/str(pid)
critical=0;last_cleanup=0;captured=False
with Path('reports/memory-live.log').open('a',buffering=1) as log:
 while root.exists():
  try:
   mem={l.split(':',1)[0]:int(l.split()[1]) for l in Path('/proc/meminfo').read_text().splitlines() if ':' in l and len(l.split())>1 and l.split()[1].isdigit()}
   status={l.split(':',1)[0]:l.split(':',1)[1].strip() for l in (root/'status').read_text().splitlines() if ':' in l}
   avail=mem.get('MemAvailable',0);swap=mem.get('SwapFree',0)
   log.write(f"{time.time():.3f} available_kib={avail} swapfree_kib={swap} rss={status.get('VmRSS')} swapped={status.get('VmSwap')} threads={status.get('Threads')}\n")
   if os.environ.get('DTR_PROFILE')=='1' and avail<122880 and not captured:
    try:
     Path(f'reports/memory-pressure-{pid}-smaps.txt').write_text((root/'smaps').read_text())
     Path(f'reports/memory-pressure-{pid}-status.txt').write_text((root/'status').read_text());captured=True
    except OSError:pass
   # Unity owns collection and asynchronous atlas lifetime. Do not force scene
   # scans/GC every thirty seconds while the player is fighting.
   # GPU pages cannot be swapped. Free swap alone did not prevent the
   # measured OOM at ~24 MiB available with ~190 MiB swap still unused.
   critical=critical+1 if avail<24576 or (avail<32768 and swap<32768) else 0
   if critical>=8:
    (Path('reports')/'critical-status.txt').write_text((root/'status').read_text())
    (Path('reports')/'critical-smaps.txt').write_text((root/'smaps').read_text())
    log.write('EXIT: sustained critical RAM pressure; requested SIGTERM\n');os.kill(pid,signal.SIGTERM);break
   time.sleep(1)
  except (FileNotFoundError,ProcessLookupError):break
