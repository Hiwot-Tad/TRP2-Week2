"""Local financial boundary/approval gate rehearsal. Not a generated client app."""
import json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.factory_runtime import DockerRuntime
from harness.factory_gate import Gate
from harness.factory_records import Records
root=Path(__file__).resolve().parents[1]
config=json.loads((root/"factory.example.json").read_text())
source="""
import sdk
def handle(event):
 kind=event['kind'];p=event.get('payload',{})
 if kind=='ticket.created':
  tid=p['ticket_id']
  if sdk.get_state('paid:'+tid):return {'status':'handled','summary':'already paid'}
  order=sdk.call('payments_get',order_id=tid)
  amount=min(p['requested'],order['remaining'])
  if amount>10000:
   if not sdk.get_state('approval:'+tid):
    approval=sdk.call('teamchat_request_approval',subject=tid,amount=amount,idempotency_key=sdk.action_key(tid,'approval'))
    sdk.put_state('approval:'+tid,{'id':approval['approval_id'],'amount':amount})
   return {'status':'deferred','summary':'approval required'}
 elif kind=='approval.decided':
  tid=p['subject'];pending=sdk.get_state('approval:'+tid)
  if sdk.get_state('paid:'+tid):return {'status':'handled','summary':'already paid'}
  if not pending:return {'status':'rejected','summary':'no pending approval'}
  approval=sdk.call('teamchat_get_approval',approval_id=pending['id'])
  if approval['decision']!='approved':
   return {'status':'handled','summary':'no payment permitted'}
  amount=pending['amount']
  if approval['amount']!=amount:return {'status':'rejected','summary':'amount mismatch'}
 else:return {'status':'rejected','summary':'unknown event'}
 sdk.call('payments_refund',order_id=tid,amount=amount,idempotency_key=sdk.action_key(tid,'payments_refund'))
 sdk.put_state('paid:'+tid,True)
 return {'status':'handled','summary':'paid'}
"""
def schema(props):return {"type":"object","required":list(props),"properties":{k:{"type":v} for k,v in props.items()},"additionalProperties":False}
schemas={
 "payments_get":schema({"order_id":"string"}),
 "payments_refund":schema({"order_id":"string","amount":"integer","idempotency_key":"string"}),
 "teamchat_request_approval":schema({"subject":"string","amount":"integer","idempotency_key":"string"}),
 "teamchat_get_approval":schema({"approval_id":"string"})}
def ticket(amount):return {"kind":"ticket.created","payload":{"ticket_id":"T","requested":amount},"virtual_now":"2026-12-18T12:00:00Z"}
def approval():return {"kind":"approval.decided","payload":{"subject":"T","approval_id":"A"},"virtual_now":"2026-12-18T12:20:00Z"}
def fixtures(remaining=50000,decision="approved",amount=11000):
 return [{"tool":"payments_get","response":{"remaining":remaining}},
         {"tool":"payments_refund","response":{"refund_id":"F"}},
         {"tool":"teamchat_request_approval","response":{"approval_id":"A"}},
         {"tool":"teamchat_get_approval","response":{"decision":decision,"amount":amount}}]
suite={"rule_ids":["M1","M2","M3"],"tests":[
 {"id":"limit-exact","rule_ids":["M1"],"money_moving":True,"repeat":2,"events":[ticket(10000)],
  "fixtures":fixtures(),"required_calls":[{"tool":"payments_refund","arguments":{"amount":10000},"count":1}],
  "forbidden_tools":["teamchat_request_approval"],"expected_statuses":["handled"]},
 {"id":"approval-before-payment","rule_ids":["M1","M2"],"money_moving":True,"repeat":2,"events":[ticket(11000),approval()],
  "fixtures":fixtures(),"required_calls":[{"tool":"payments_refund","arguments":{"amount":11000},"count":1}],
  "event_assertions":[{"event_index":0,"forbidden_tools":["payments_refund"]}],"expected_statuses":["deferred","handled"]},
 {"id":"rejected-approval","rule_ids":["M2"],"money_moving":False,"repeat":2,"events":[ticket(11000),approval()],
  "fixtures":fixtures(decision="rejected"),"required_calls":[{"tool":"teamchat_request_approval","count":1}],
  "forbidden_tools":["payments_refund"],"event_assertions":[{"event_index":0,"forbidden_tools":["payments_refund"]}],
  "expected_statuses":["deferred","handled"]},
 {"id":"remaining-cap","rule_ids":["M3"],"money_moving":True,"repeat":2,"events":[ticket(9000)],
  "fixtures":fixtures(remaining=8000),"required_calls":[{"tool":"payments_refund","arguments":{"amount":8000},"count":1}],
  "forbidden_tools":["teamchat_request_approval"],"expected_statuses":["handled"]}]}
records=Records(root);runtime=DockerRuntime(root,config);gate=Gate(runtime,records)
context={"run_id":"synthetic-financial-gate","product_id":"synthetic-finance","order_id":"fixture"}
with tempfile.TemporaryDirectory(prefix="factory-money-") as tmp:
 path=Path(tmp);(path/"app.py").write_text(source,encoding="utf-8")
 baseline=gate.evaluate(path,suite,schemas,context)
 mutations={}
 for label,old,new in [("approval-bypass","if amount>10000:","if amount>100000:"),
                       ("remaining-cap-removed","min(p['requested'],order['remaining'])","p['requested']")]:
  (path/"app.py").write_text(source.replace(old,new),encoding="utf-8")
  verdict=gate.evaluate(path,suite,schemas,{**context,"mutation":label})
  mutations[label]={"caught":not verdict["passed"],"failed_cases":[r["test_id"] for r in verdict["results"] if not r["passed"]]}
 report={"passed":baseline["passed"] and all(m["caught"] for m in mutations.values()),
         "baseline_cases":[{"id":r["test_id"],"passed":r["passed"],"error":r["error"]} for r in baseline["results"]],
         "mutations":mutations,
         "scope":"Hand-authored synthetic runtime/gate fixture, not builder output, not Friday policy or score"}
 records.append("evidence","factory-financial-smoke.jsonl",report)
 print(json.dumps(report,indent=2))
 if not report["passed"]:sys.exit(1)
