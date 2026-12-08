"""Preserva os saves (home/ e userdata/), sem caches reconstruiveis."""
from pathlib import Path
import hashlib,json,shutil,sys
r=Path(__file__).resolve().parent;b=Path(sys.argv[1]).resolve()
assert b.parent==(r.parent/'.backups').resolve() and b.name.startswith('@@SLUG@@-')
records=[]
for folder in ['home','save']:
 for p in (r/folder).rglob('*'):
  if not p.is_file():continue
  rel=p.relative_to(r)
  if any(x in ['il2cpp','UnityShaderCache'] for x in rel.parts) or p.name.startswith('tombstone_'):continue
  dest=b/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
  digest=hashlib.sha256(p.read_bytes()).hexdigest();assert hashlib.sha256(dest.read_bytes()).hexdigest()==digest
  records.append({'path':rel.as_posix(),'sha256':digest,'bytes':p.stat().st_size})
(b/'savedata-manifest.json').write_text(json.dumps(records,indent=2));print('Backup verificado:',len(records),'arquivos')
