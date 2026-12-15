"""Re-plan already observed facts offline. Proposals are not grader results."""
import argparse,json,tempfile,hashlib,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.app import RefundDesk,ticket_record,local_date
from harness.policy import plan
from harness.store import Store
root=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument('--run-id',required=True);a.add_argument('--output',required=True,type=Path);args=a.parse_args()
rows=[json.loads(x) for x in (root/'evidence/live-services.jsonl').read_text().splitlines()]
rows=[x for x in rows if x['run_id']==args.run_id and isinstance(x.get('response'),dict)]
deliveries=[json.loads(x) for x in (root/'deliveries'/(args.run_id+'.jsonl')).read_text().splitlines()]
results=[];seen=set()
with tempfile.TemporaryDirectory() as tmp:
 app=RefundDesk({},'offline',Store(Path(tmp)/'s.sqlite'))
 for d in deliveries:
  tid=d['payload'].get('ticket_id')
  if not tid or tid in seen:continue
  seen.add(tid)
  before=[x for x in rows if x['at']<=d['at']]
  raw=ticket_record(next(x['response'] for x in reversed(before) if x['tool']=='helpdesk_get_ticket' and x['arguments']['ticket_id']==tid))
  oid=raw.get('order_id') or d['payload'].get('order_id')
  candidates=[x['response'] for x in before if x['tool']=='payments_get_order' and x['arguments']['order_id']==oid]
  order=candidates[-1].get('order',candidates[-1]) if candidates else None
  histories=[x['response'] for x in before if x['tool']=='helpdesk_customer_returns' and x['arguments']['customer']==raw.get('customer')]
  count=histories[-1].get('count',0) if histories else 0
  nt,no,_=app.normalize(raw,order,d['virtual_now'],oid)
  pv='2' if d['response']['served_by_version']=='1.1.0' else '1'
  proposal=plan(nt,no,local_date(d['virtual_now']),pv,count)
  results.append({'ticket_id':tid,'action':proposal['action'],'amount':proposal['amount'],'reason':proposal['reason'],'assumptions':nt.get('parser_assumptions',[])})
report={'scope':'Offline planner proposals only, no service effects and no grader outcome claim. Failed service reads are excluded; facts use the last successful observed response before the delivery answer.','run_id':args.run_id,'app_sha256':hashlib.sha256((root/'harness/app.py').read_bytes()).hexdigest(),'proposals':results}
args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'proposals':len(results),'side_effects':0}))
