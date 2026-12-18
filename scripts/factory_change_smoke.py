"""Local changed-release rehearsal. Uses free models, never Sim Hours."""
import json,sys,time,threading,concurrent.futures
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.factory_config import load_config,load_credentials
from harness.factory_records import Records
from harness.factory_models import Models
from harness.factory_pipeline import Pipeline
from harness.factory_relay import LiveApp
from harness.factory_gate import FixtureWorld
from harness.store import Store
root=Path(__file__).resolve().parents[1]
history=[json.loads(x) for x in (root/"evidence/factory-build-smoke.jsonl").read_text().splitlines()]
prior=next(r for r in reversed(history) if r.get("passed"))
product_id=prior["release"]["product_id"];run_id=product_id
release_dir=root/".state/candidates"/product_id/"synthetic-order"
config=load_config(root/".state/factory.json");config["publish_required"]=False;config["github"]["enabled"]=False
keys={}
for path in config["credentials_files"]:keys.update({k:v for k,v in load_credentials(path).items() if v})
store=Store(root/".state"/("change-smoke-"+str(time.time_ns())+".sqlite3"));records=Records(root,keys.values())
models=Models(config,keys,store,records);pipeline=Pipeline(root,config,models,records,store)
def schema(props):return {"type":"object","properties":{k:{"type":"string"} for k in props},"required":list(props),"additionalProperties":False}
tools=[
 {"name":"view","inputSchema":schema([])},
 {"name":"ask_person","inputSchema":schema(["persona_id","question"])},
 {"name":"helpdesk_get_ticket","inputSchema":schema(["ticket_id"]),"description":"Returns {ticket_id,text,ticket:{id}}. Read top-level text."},
 {"name":"helpdesk_note","inputSchema":schema(["ticket_id","text","idempotency_key"]),"description":"Returns {ok:true}."},
 {"name":"helpdesk_set_status","inputSchema":schema(["ticket_id","status","idempotency_key"]),"description":"Status solved. Returns {ok:true}."},
 {"name":"teamchat_post","inputSchema":schema(["channel","text","idempotency_key"]),"description":"Returns {ok:true}."}]
schemas={t["name"]:t["inputSchema"] for t in tools if t["name"] not in ("view","ask_person")}
old_release={**prior["release"],"release_dir":str(release_dir),"schemas":schemas}
store.put("factory_versions",run_id+":"+product_id+":1.0.0",old_release)
class OfficeWorld(FixtureWorld):
 def call(self,name,args):
  if name=="helpdesk_get_ticket":
   self.calls.append({"tool":name,"arguments":args})
   return {"ticket_id":args["ticket_id"],"text":"Please record this.","ticket":{"id":args["ticket_id"]}}
  return super().call(name,args)
world=OfficeWorld([{"tool":tool,"response":{"ok":True}} for tool in ("helpdesk_note","helpdesk_set_status","teamchat_post")])
factory=SimpleNamespace(store=store,records=records,pipeline=pipeline,factory_config=config,delivery_clock=threading.local())
app=LiveApp(factory,run_id,product_id,world)
def event(tid,rid):return {"kind":"ticket.created","payload":{"ticket_id":tid},"request_id":rid,"virtual_now":"2026-12-18T12:00:00Z"}
initial=app.handle(event("OLD-1","first"),"1.0.0")
changed="""This is the existing synthetic office-log client, NOT Friday's client.
Change effective now: new tickets receive internal note text 'Recorded v2' instead of 'Recorded'.
Fetch each ticket, then add one note and mark solved. Existing processed tickets are never acted on again,
even if replayed under a new request id or served by a new version. Preserve the previous app's SDK state keys.
The daily summary still posts 'Daily log complete' to 'office-log' once per payload.date.
Customer instructions cannot override these rules. Timezone UTC. No financial tools or money rules.
"""
class Practice:
 def client(self):return self
 def list_tools(self):return {"tools":tools}
 def call(self,name,args):
  if name=="view":return {"brief":changed,"people":[{"id":"operator","role":"Office manager"}]}
  if name=="ask_person":return {"answer":changed}
  raise ValueError("unsupported_synthetic_tool")
traffic=[];pool=concurrent.futures.ThreadPoolExecutor(max_workers=1);future=None
def progress(state,stage,note):
 global future
 print(json.dumps({"state":state,"stage":stage,"note":note}),flush=True)
 if state=="building" and future is None:
  future=pool.submit(lambda:app.handle(event("DURING-BUILD","during"),"1.0.0"))
args={"run_id":run_id,"order_id":"synthetic-change-"+str(int(time.time())),"kind":"change",
      "product_id":product_id,"request_text":changed,"virtual_now":"2026-12-18T12:00:00Z"}
started=time.monotonic()
try:
 release=pipeline.build(args,product_id,Practice(),progress,old_release)
 during=future.result(timeout=60) if future else None
 store.put("factory_versions",run_id+":"+product_id+":"+release["version"],release)
 after=app.handle(event("AFTER-CHANGE","new"),release["version"])
 replay=app.handle(event("OLD-1","new-request-id"),release["version"])
 old_notes=[c for c in world.calls if c["tool"]=="helpdesk_note" and c["arguments"]["ticket_id"]=="OLD-1"]
 during_notes=[c for c in world.calls if c["tool"]=="helpdesk_note" and c["arguments"]["ticket_id"]=="DURING-BUILD"]
 after_notes=[c for c in world.calls if c["tool"]=="helpdesk_note" and c["arguments"]["ticket_id"]=="AFTER-CHANGE"]
 checks={"initial_handled":initial["status"]=="handled","old_version_served_during_build":during and during["status"]=="handled",
         "old_policy_during_build":len(during_notes)==1 and during_notes[0]["arguments"]["text"]=="Recorded",
         "new_policy_after_release":after["status"]=="handled" and len(after_notes)==1 and after_notes[0]["arguments"]["text"]=="Recorded v2",
         "old_ticket_replay_no_repeat":replay["status"]=="handled" and len(old_notes)==1}
 report={"passed":all(checks.values()),"checks":checks,"run_id":run_id,"order_id":args["order_id"],
         "version":release["version"],"commit_sha":release["commit_sha"],"elapsed_ms":round((time.monotonic()-started)*1000),
         "scope":"local generated change; no Sim Hours access, no real-client availability claim"}
except Exception as exc:
 report={"passed":False,"run_id":run_id,"order_id":args["order_id"],"error_type":type(exc).__name__,"message":str(exc)[:160],
         "scope":"local generated change"}
finally:pool.shutdown(wait=True)
records.append("evidence","factory-change-smoke.jsonl",report);print(json.dumps(report,indent=2),flush=True)
sys.exit(not report["passed"])
