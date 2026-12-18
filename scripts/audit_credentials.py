"""Check only public project files; print file paths, never credential values."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.store import Store
root=Path(__file__).resolve().parents[1]
registration=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
values=[registration['relay_key']]
from harness.factory_config import load_credentials
for name in ('keys.env','runtime.env'):
 candidate=Path(sys.argv[1]).parent/name
 if candidate.exists():values.extend(load_credentials(candidate).values())
for record in Store(root/'.state/state.sqlite3').all('orders').values():
 w=record.get('args',{}).get('world',{})
 values.extend(str(w[k]) for k in ['factory_token','app_token'] if w.get(k))
keys={v.encode() for v in values if len(v)>=12}
findings=[];count=0
for p in root.rglob('*'):
 if not p.is_file() or any(part in ['.git','.state','__pycache__'] for part in p.relative_to(root).parts):continue
 count+=1
 if any(value in p.read_bytes() for value in keys):findings.append(str(p.relative_to(root)))
print(json.dumps({'scanned_public_files':count,'credential_matches':findings}))
raise SystemExit(bool(findings))
