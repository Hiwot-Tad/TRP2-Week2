import json,sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.store import Store
root=Path(__file__).resolve().parents[1];s=Store(root/'.state/state.sqlite3')
run_ids=sorted({v.get('run_id') for v in s.all('orders').values() if v.get('run_id')})
run_id=sys.argv[1] if len(sys.argv)>1 else (run_ids[-1] if run_ids else None)
orders=[{k:v.get(k) for k in ['run_id','product_id','state','stage','note']} for key,v in s.all('orders').items() if v.get('run_id')==run_id and ':' in key]
tickets={k:v for k,v in s.all('tickets').items() if k.startswith(str(run_id)+':')};events=[]
message_ids={k for k,v in s.all('inbox').items() if v.get('run_id')==run_id}
p=root/'evidence/relay-events.jsonl'
if p.exists():events=[json.loads(x) for x in p.read_text().splitlines()]
print(json.dumps({'orders':orders,'live_versions':[v['version'] for k,v in s.all('products').items() if k.startswith(str(run_id)+':')],'ticket_count':len(tickets),'pending_approvals':sum(bool(x.get('pending')) for x in tickets.values()),'finished_tickets':sum(bool(x.get('done')) for x in tickets.values()),'ticket_actions':dict(Counter(x['plan']['action'] for x in tickets.values())),'last_errors':[x for x in events if x['kind'] in ['error','build_error','poll_error'] and (x.get('run_id')==run_id or x.get('message_id') in message_ids)][-3:]},indent=2))
