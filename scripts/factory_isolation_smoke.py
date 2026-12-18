"""Real local Docker checks, no provider calls and no Sim Hours attempts."""
import json,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.factory_runtime import DockerRuntime,Broker
from harness.factory_gate import Gate,FixtureWorld
from harness.factory_records import Records
from harness.store import Store

root=Path(__file__).resolve().parents[1]
config=json.loads((root/"factory.example.json").read_text())
runtime=DockerRuntime(root,config);runtime.preflight();results=[]
# This is a synthetic plumbing smoke, NOT the Friday client's app.
with tempfile.TemporaryDirectory(prefix="factory-isolation-") as tmp:
 path=Path(tmp);candidate=path/"candidate";candidate.mkdir()
 (candidate/"app.py").write_text("""
import os,socket
from pathlib import Path
import sdk
def handle(event):
 if event['kind']=='isolation.probe':
  assert not os.environ.get('NVIDIA_API_KEY')
  assert not os.environ.get('GEMINI_API_KEY')
  assert not Path('/examiner/suite.json').exists()
  try: assert not Path('/root/.config').exists()
  except PermissionError: pass
  return {'status':'handled','summary':'isolated'}
 tid=event['payload']['ticket_id']
 key=sdk.action_key(tid,'note')
 if not sdk.get_state('done:'+tid):
  sdk.call('helpdesk_note',ticket_id=tid,text='checked',idempotency_key=key)
  sdk.put_state('done:'+tid,True)
 return {'status':'handled','summary':'recorded'}
""",encoding="utf-8")
 schemas={"helpdesk_note":{"type":"object","required":["ticket_id","text","idempotency_key"],
                          "properties":{"ticket_id":{"type":"string"},"text":{"type":"string"},"idempotency_key":{"type":"string"}}}}
 tests=[]
 for i in range(3):
  tests.append({"id":"synthetic-"+str(i),"rule_ids":["S1"],"money_moving":False,"repeat":2,
                "events":[{"kind":"ticket.created","payload":{"ticket_id":"T"+str(i)},"virtual_now":"2026-12-18T09:00:00Z"}],
                "fixtures":[{"tool":"helpdesk_note","response":{"ok":True}}],
                "required_calls":[{"tool":"helpdesk_note","arguments":{"text":"checked"},"count":1}],
                "expected_statuses":["handled"]})
 context={"run_id":"local-isolation-smoke","order_id":"synthetic","product_id":"synthetic"}
 record=Records(root);gate=Gate(runtime,record)
 verdict=gate.evaluate(candidate,{"rule_ids":["S1"],"tests":tests},schemas,context)
 results.append({"check":"black_box_repeat_and_state","passed":verdict["passed"]})
 broker=Broker(FixtureWorld([]),Store(path/"health.sqlite3"),"smoke","synthetic",{})
 health=runtime.invoke(candidate,{"kind":"isolation.probe"},broker,context)
 results.append({"check":"no_provider_keys_or_examiner_mount","passed":health["summary"]=="isolated"})
 (candidate/"app.py").write_text("def handle(event):\n return {'status':'handled','summary':'fake'}\n",encoding="utf-8")
 bad=gate.evaluate(candidate,{"rule_ids":["S1"],"tests":tests},schemas,{**context,"mutation":"no_op"})
 results.append({"check":"gate_rejects_noop","passed":not bad["passed"]})
 record.append("evidence","factory-isolation-smoke.jsonl",{"results":results,
               "scope":"synthetic local Docker plumbing, not an official Factory or Friday run"})
 print(json.dumps(results,indent=2))
 if not all(r["passed"] for r in results):sys.exit(1)
