import sys,json,time
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.store import Store
from harness.mcp_client import MCP,unwrap
root=Path(__file__).resolve().parents[1];run_id=sys.argv[1];store=Store(root/'.state/state.sqlite3')
order=next(v for v in store.all('orders').values() if v.get('run_id')==run_id)
w=order['args']['world'];c=MCP(w['mcp_url'],w['factory_token']);c.initialize()
for _ in range(90):
 try:
  r=unwrap(c.call('view',{}));r=r.get('data',r).get('run',{})
  count=sum(1 for k in store.all('deliveries') if k.startswith(run_id+':'))
  summary={'checked_at':datetime.now(timezone.utc).isoformat(),'run_id':run_id,'clock':r.get('clock'),'now_ms':r.get('now_ms'),'phase':(r.get('phase') or {}).get('id'),'ended':r.get('ended'),'end_reason':r.get('end_reason'),'delivery_answers':count}
  (root/'evidence'/('run-status-'+run_id+'.json')).write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
  if r.get('ended'):break
 except Exception as e:print(json.dumps({'run_id':run_id,'monitor_error_type':type(e).__name__}),flush=True)
 time.sleep(30)
