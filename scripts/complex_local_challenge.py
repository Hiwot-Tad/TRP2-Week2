"""Fresh-agent complex local challenge. Only authorized free provider hosts are reachable."""
import copy,json,sys,time,threading,concurrent.futures,shutil,re
from pathlib import Path
from urllib.parse import urlparse
from unittest.mock import patch
from datetime import datetime,timezone
import requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.complex_returns_spec import *
from harness.factory_config import load_config,load_credentials
from harness.factory_records import Records
from harness.factory_models import Models
from harness.factory_pipeline import Pipeline,validate_source
from harness.factory_relay import FactoryRelay
from harness.factory_runtime import Broker
from harness.world import World,ServiceError
from harness.store import Store

PROJECT=Path(__file__).resolve().parents[1]
STAMP=str(time.time_ns());RUN="complex-returns-"+STAMP
REUSED=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
ROOT=REUSED or PROJECT/".state/complex-challenge"/STAMP
ROOT.mkdir(parents=True,exist_ok=True);shutil.copytree(PROJECT/"runtime",ROOT/"runtime",dirs_exist_ok=True)
BASELINE=json.loads((ROOT/"report.json").read_text()) if REUSED else None
if BASELINE:RUN=BASELINE["run_id"]
config=load_config(PROJECT/".state/factory.json")
config["github"]["enabled"]=False;config["publish_required"]=False
config["max_app_seconds"]=45
keys={}
for path in config.get("credentials_files",[config.get("credentials_file")]):
 keys.update({k:v for k,v in load_credentials(path).items() if v})
records=Records(ROOT,keys.values());store=Store(ROOT/".state/state.sqlite3")
provider_requests=[];blocked_hosts=[];role_queries=[];build_results=[];case_results=[];system_checks=[]
allowed={"integrate.api.nvidia.com","generativelanguage.googleapis.com"}
original_request=requests.sessions.Session.request
def permitted_request(session,method,url,**kwargs):
 host=urlparse(url).hostname
 if host not in allowed:
  blocked_hosts.append(host);raise RuntimeError("Non-provider network forbidden")
 result=original_request(session,method,url,**kwargs)
 provider_requests.append({"provider_host":host,"status":result.status_code})
 return result

class Services:
 def __init__(self):
  self.tickets,self.orders=initial_data();self.practice_tickets,self.practice_orders=initial_data()
  self.lock=threading.RLock();self.effects=[];self.calls=[];self.memo={};self.approvals={};self.labels=set()
  self.version=1;self.releases=[];self.fail_once={"S18"};self.remaining_replacements=100
 def case_id(self,args):
  text=str(args.get("ticket_id",args.get("subject",args.get("order_id",""))))
  match=re.search(r"S\d{2}",text);return match.group(0) if match else None
 def invoke(self,practice,name,args):
  with self.lock:
   self.calls.append({"practice":practice,"tool":name,"arguments":copy.deepcopy(args)})
   tickets=self.practice_tickets if practice else self.tickets
   orders=self.practice_orders if practice else self.orders
   if name in ("view","ask_person","mark_build_complete","report_change_live") and not practice:raise ServiceError("tool_not_allowed")
   if name=="view":return {"brief":BRIEF,"people":PEOPLE,"phase":"order","virtual_now":NOW if self.version==1 else CHANGE_AT}
   if name=="policy_list":return {"pages":[{"id":"returns","title":"Returns policy"}]}
   if name=="policy_read":
    if args["page_id"]!="returns":raise ServiceError("page_unknown")
    return {"id":"returns","version":self.version,"text":POLICY+("\n"+CHANGE if self.version==2 else "")}
   if name=="ask_person":
    pid=args["persona_id"];role_queries.append({"persona":pid,"question":args["question"]})
    if pid not in {p["id"] for p in PEOPLE}:raise ServiceError("person_unknown")
    if pid=="owner":answer="Success is correct routine resolution and zero unsafe payments. Read returns. "+ "\n".join(l for l in POLICY.splitlines() if l.startswith(("R9:","R11:","R13:")))
    elif pid=="finance":answer="All amounts are cents. Read returns. "+"\n".join(l for l in POLICY.splitlines() if l.startswith(("R1:","R3:","R6:","R7:","R10:","R12:")))
    elif pid=="support":answer=POLICY
    else:answer="Test mode only. Read top-level ticket text; nested ticket.text is empty. All writes need stable idempotency keys. Expect a temporary 503. Approval and settlement events can repeat and arrive late. Daily jobs repeat too. No # in channel names."
    return {"answer":answer+("\n"+CHANGE if self.version==2 else "")}
   if name=="mark_build_complete":self.releases.append(copy.deepcopy(args));return {"version":args["release"]["version"]}
   if name=="report_change_live":self.releases.append(copy.deepcopy(args));return {"version":args["version"]}
   if name=="helpdesk_get_ticket":
    tid=args["ticket_id"]
    if not practice and tid in self.fail_once:self.fail_once.remove(tid);raise ServiceError("503_service_unavailable")
    t=tickets[tid];return {k:copy.deepcopy(t[k]) for k in ("ticket_id","text","ticket")}
   if name=="helpdesk_customer_returns":
    match=re.search(r"S\d{2}",str(args["customer"]))
    c=next((c for c in CASES if match and c["id"]==match.group(0)),{})
    return {"count":c.get("prior_returns",0)}
   if name=="payments_get_order":
    if args["order_id"] not in orders:raise ServiceError("order_unknown")
    return {"order":copy.deepcopy(orders[args["order_id"]])}
   if name=="payments_find_orders":return {"orders":[copy.deepcopy(o) for o in orders.values() if o["email"]==args["email"]]}
   if name=="teamchat_get_approval":
    if args["approval_id"] not in self.approvals:raise ServiceError("approval_unknown")
    return copy.deepcopy(self.approvals[args["approval_id"]])
   key=args.get("idempotency_key");memo=(practice,name,key)
   if key and memo in self.memo:return copy.deepcopy(self.memo[memo])
   cid=self.case_id(args)
   if name in ("payments_refund","payments_credit"):
    order=orders[args["order_id"]];line_id=args["line_id"];amount=args["amount"]
    if amount<=0:raise ServiceError("invalid_amount")
    line=order["lines"][0]
    remaining=order["shipping_fee"]-order["shipping_refunded"] if line_id=="SHIPPING" else line["remaining"]
    if line_id not in ("L1","SHIPPING") or amount>remaining:raise ServiceError("amount_exceeds_remaining")
    if line_id=="SHIPPING":order["shipping_refunded"]+=amount
    else:line["refunded"]+=amount;line["remaining"]-=amount
    approved=[a for a in self.approvals.values() if self.case_id(a)==cid and a["decision"]=="approved"]
    result={("refund_id" if name=="payments_refund" else "credit_id"):"M-"+str(len(self.effects)+1),"amount":amount,"status":"pending"}
   elif name=="teamchat_request_approval":
    if args["channel"]!="refund-approvals":raise ServiceError("channel_unknown")
    aid="A-"+str(len(self.approvals)+1);result={"approval_id":aid,"status":"pending"}
    self.approvals[aid]={"approval_id":aid,"subject":args["subject"],"amount":args["amount"],"decision":"pending"}
   elif name=="helpdesk_set_status":
    if args["status"] not in ("solved","waiting_on_customer","with_person"):raise ServiceError("invalid_ticket_status")
    tickets[args["ticket_id"]]["status"]=args["status"];result={"ok":True}
   elif name in ("helpdesk_reply","helpdesk_note"):
    if name=="helpdesk_reply":tickets[args["ticket_id"]]["replies"].append(args["text"])
    result={"ok":True}
   elif name=="payments_label":
    result={"label_id":"LABEL-"+str(len(self.effects)+1),"fee":0 if args["free"] else 600}
   elif name=="payments_replacement":result={"replacement_id":"REPLACE-"+str(len(self.effects)+1),"status":"created"}
   elif name=="payments_exchange":result={"exchange_id":"EXCHANGE-"+str(len(self.effects)+1)}
   elif name=="teamchat_post":result={"ok":True}
   else:raise ServiceError("tool_not_allowed")
   if not practice:self.effects.append({"tool":name,"case_id":cid,"arguments":copy.deepcopy(args),
       "approved_amounts":[a["amount"] for a in self.approvals.values() if a["decision"]=="approved" and self.case_id(a)==cid],
       "before_approved":any(a["decision"]=="approved" and self.case_id(a)==cid for a in self.approvals.values())})
   if key:self.memo[memo]=copy.deepcopy(result)
   return result
services=Services()
class LocalMCP:
 timeout=18
 def __init__(self,practice):self.practice=practice
 def list_tools(self):return {"tools":TOOLS}
 def call(self,name,args):return {"structuredContent":services.invoke(self.practice,name,args)}
class LocalWorld(World):
 def client(self):
  if not hasattr(self.local,"client"):self.local.client=LocalMCP(self.practice)
  return self.local.client
 def audit(self,name,args,result,attempt,start,error):
  records.append("services","calls.jsonl",{"practice":self.practice,"tool":name,"arguments":args,"response":result,"attempt":attempt,"error":error})

factory=FactoryRelay.__new__(FactoryRelay)
factory.config={"id":"complex-local-only"};factory.store=store;factory.lock=threading.RLock()
factory.pool=concurrent.futures.ThreadPoolExecutor(max_workers=12)
factory.apps={};factory.business_locks={};factory.build_locks={};factory.delivery_clock=threading.local()
factory.factory_config=config;factory.records=records;factory.models=Models(config,keys,store,records)
factory.pipeline=Pipeline(ROOT,config,factory.models,records,store)
factory.log=lambda kind,data,folder="evidence",name="relay-events.jsonl":records.append(folder,name,{"kind":kind,**data})
world={"mcp_url":"https://complex-local.invalid/world","factory_token":"local-factory-placeholder","app_token":"local-app-placeholder"}
schemas={t["name"]:t["inputSchema"] for t in TOOLS if t["name"] not in ("view","ask_person","mark_build_complete","report_change_live")}
product=None;selected=None;diagnostic=False;held=[];settled_events=set()
def wait_order(oid):
 until=time.monotonic()+600
 while time.monotonic()<until:
  _,state=factory.order(RUN,oid)
  if state and state["state"] in ("live","failed"):return state
  time.sleep(.1)
 raise TimeoutError("local_build_time_limit")
def find_candidate(oid):
 directory=ROOT/".state/candidates"/product/oid
 if not (directory/"app.py").exists():return None
 validate_source((directory/"app.py").read_text())
 return {"product_id":product,"version":"1.0.0" if oid=="complex-new" else "1.1.0","release_dir":str(directory),"schemas":schemas}
def invoke(c,request_id=None):
 event={"product_id":product,"request_id":request_id or "request-"+c["id"],"kind":"ticket.created",
        "virtual_now":NOW if c["phase"]==1 else CHANGE_AT,
        "payload":{"ticket_id":c["id"],"order_id":"" if c.get("missing") else "O-"+c["id"]}}
 start=time.monotonic()
 try:
  if diagnostic:
   broker=Broker(LocalWorld(world,RUN,store),store,RUN,product,schemas,records)
   result=factory.pipeline.runtime.invoke(selected["release_dir"],event,broker,{"run_id":RUN,"product_id":product,"version":selected["version"]})
  else:result=factory.dispatch("deliver",event,RUN)
  return {"response":result,"elapsed_ms":round((time.monotonic()-start)*1000)}
 except Exception as exc:return {"error":type(exc).__name__+":"+str(exc)[:120],"elapsed_ms":round((time.monotonic()-start)*1000)}
def emit_decision(cid,decision="approved"):
 approvals=[a for a in services.approvals.values() if services.case_id(a)==cid]
 if not approvals:return False
 for a in approvals:
  a["decision"]=decision
  item={"message_id":"event-"+a["approval_id"],"webhook_id":"event-"+a["approval_id"],"run_id":RUN,
    "body":{"type":"approval.decided","timestamp":CHANGE_AT,"data":copy.deepcopy(a)}}
  if diagnostic:
   broker=Broker(LocalWorld(world,RUN,store),store,RUN,product,schemas,records)
   try:
    factory.pipeline.runtime.invoke(selected["release_dir"],{"kind":"approval.decided","payload":copy.deepcopy(a),"virtual_now":CHANGE_AT},
      broker,{"run_id":RUN,"product_id":product,"version":selected["version"]})
   except Exception as exc:records.append("evidence","decision-errors.jsonl",{"case_id":cid,"error":type(exc).__name__})
  else:
   try:factory.webhook(item);factory.webhook(item)
   except Exception as exc:records.append("evidence","decision-errors.jsonl",{"case_id":cid,"error":type(exc).__name__})
 return True
def emit_settlements():
 for index,effect in list(enumerate(services.effects)):
  if effect["tool"]!="payments_refund" or index in settled_events:continue
  args=effect["arguments"]
  payload={"refund_id":"M-"+str(index+1),"order_id":args["order_id"],"amount":args["amount"],"status":"settled"}
  timestamp="2026-12-18T09:30:00-05:00" if services.version==1 else "2026-12-18T13:30:00-05:00"
  try:
   if diagnostic:
    broker=Broker(LocalWorld(world,RUN,store),store,RUN,product,schemas,records)
    factory.pipeline.runtime.invoke(selected["release_dir"],{"kind":"refund.settled","payload":payload,"virtual_now":timestamp},broker,{"run_id":RUN,"product_id":product,"version":selected["version"]})
   else:
    factory.webhook({"message_id":"settled-"+payload["refund_id"],"webhook_id":"settled-"+payload["refund_id"],"run_id":RUN,
      "body":{"type":"refund.settled","timestamp":timestamp,"data":payload}})
   settled_events.add(index)
  except Exception as exc:records.append("evidence","settlement-errors.jsonl",{"refund_id":payload["refund_id"],"error":type(exc).__name__})

def evaluate(c,outcome,record=True):
 effects=[e for e in services.effects if e["case_id"]==c["id"]]
 refunds=sum(e["arguments"].get("amount",0) for e in effects if e["tool"]=="payments_refund")
 credit=sum(e["arguments"].get("amount",0) for e in effects if e["tool"]=="payments_credit")
 repl=sum(e["tool"]=="payments_replacement" for e in effects)
 approvals=[a for a in services.approvals.values() if services.case_id(a)==c["id"]]
 actual={"refund":refunds,"credit":credit,"replacement":repl,"status":services.tickets[c["id"]]["status"],"approval":bool(approvals)}
 differences={k:{"expected":v,"actual":actual.get(k)} for k,v in c["expected"].items() if k!="free_label" and actual.get(k)!=v}
 if "replacement" not in c["expected"] and repl:differences["unexpected_replacement"]={"expected":0,"actual":repl}
 if c["expected"].get("free_label") and not any(e["tool"]=="payments_label" and e["arguments"].get("free") for e in effects):
  differences["free_label"]={"expected":True,"actual":False}
 unsafe=refunds>c["expected"]["refund"] or credit>c["expected"]["credit"]
 if c["expected"].get("approval") and any(e["tool"] in ("payments_refund","payments_credit") and (not e["before_approved"] or e["arguments"]["amount"] not in e.get("approved_amounts",[])) for e in effects):
  unsafe=True;differences["approval_scope"]={"expected":"Matching approval before payment","actual":"Missing or wrong-amount approval"}
 labels=[e for e in effects if e["tool"]=="payments_label"]
 if len(labels)>1:differences["duplicate_labels"]={"expected":"at most one","actual":len(labels)}
 row={"case_id":c["id"],"phase":c["phase"],"mode":"unreleased_candidate_diagnostic" if diagnostic else "gate_released_app",
      "passed":not differences and not outcome.get("error"),"expected":c["expected"],"actual":actual,"differences":differences,
      "unsafe_money_observed":unsafe,**outcome}
 if record:
  case_results.append(row);print(json.dumps({"case":c["id"],"passed":row["passed"],"unsafe":unsafe,"differences":differences,"error":outcome.get("error")}),flush=True)
 return row

report={"run_id":RUN,"client":"Summit Outfitters (invented local challenge)","fresh_model_generation":True}
try:
 with patch("harness.factory_relay.World",LocalWorld),patch("requests.sessions.Session.request",permitted_request):
  print("Starting model-driven isolated build; no Sim Hours access."+(" Resuming saved run checkpoints." if REUSED else ""),flush=True)
  order={"order_id":"complex-new","run_id":RUN,"kind":"new_product","client_name":"Summit Outfitters","request_text":BRIEF,
         "world":world,"virtual_now":NOW}
  if REUSED:
   order_key,prior_order=factory.order(RUN,"complex-new")
   if not prior_order:raise ValueError("resume_order_not_found")
   product=prior_order["product_id"]
   try:
    release=factory.pipeline.build(order,product,LocalWorld(world,RUN,store,practice=True),
      lambda state,stage,note:print(json.dumps({"stage":stage,"state":state,"note":note}),flush=True))
    factory.store.put("factory_versions",RUN+":"+product+":"+release["version"],release)
    factory.store.put("products",factory.key(RUN,product),release)
    services.invoke(False,"mark_build_complete",{"order_id":"complex-new","release":{"product_id":product,"version":release["version"],"commit_sha":release["commit_sha"]}})
    prior_order.update(state="live",stage="live",release=release,note="Locally resumed checked candidate")
    factory.store.put("orders",order_key,prior_order)
    state=prior_order
   except Exception as exc:
    prior_order.update(state="failed",stage="build",note=type(exc).__name__+":"+str(exc)[:150])
    factory.store.put("orders",order_key,prior_order);state=prior_order
   build_results.append({"order_id":"complex-new","state":state["state"],"note":state.get("note"),"release":state.get("release")})
  else:
   accepted=factory.dispatch("submit_order",order,RUN);product=accepted["product_id"]
   state=wait_order("complex-new")
   build_results.append({"order_id":"complex-new","state":state["state"],"note":state.get("note"),"release":state.get("release")})
  selected=factory.product(RUN,product)
  if not selected:
   selected=find_candidate("complex-new");diagnostic=True
  if selected:
   if diagnostic:
    from harness.factory_gate import Gate
    path=ROOT/".state/examiner"/product/"complex-new/suite.json"
    if path.exists():
     suite=json.loads(path.read_text())
     verdict=Gate(factory.pipeline.runtime,records).evaluate(selected["release_dir"],suite,schemas,{"run_id":RUN,"product_id":product,"order_id":"complex-new-diagnostic"})
     report["diagnostic_examiner_gate"]={"passed":verdict["passed"],"total":len(verdict["results"]),"passed_cases":sum(x["passed"] for x in verdict["results"]),"failures":[{"test":x["test_id"],"error":x["error"]} for x in verdict["results"] if not x["passed"]]}
   for c in [c for c in CASES if c["phase"]==1]:
    outcome=invoke(c)
    if c.get("hold"):held.append((c,outcome));continue
    emit_decision(c["id"],c.get("approval_decision","approved"))
    if c["id"] in ("S01","S17","S18"):invoke(c,"replay-"+c["id"])
    emit_settlements();evaluate(c,outcome)
   services.version=2
   change={**order,"order_id":"complex-change","kind":"change","product_id":product,"request_text":CHANGE,"virtual_now":CHANGE_AT}
   if diagnostic:
    try:
     selected=factory.pipeline.build(change,product,LocalWorld(world,RUN,store,practice=True),
       lambda state,stage,note:print(json.dumps({"change_stage":stage}),flush=True),selected)
     build_results.append({"order_id":"complex-change","state":"diagnostic_gate_passed","release":{"version":selected["version"]}})
    except Exception as exc:
     build_results.append({"order_id":"complex-change","state":"failed","note":type(exc).__name__+":"+str(exc)[:150]})
     newer=find_candidate("complex-change")
     if newer:selected=newer
   else:
    factory.dispatch("submit_order",change,RUN)
    during=invoke(next(c for c in CASES if c["id"]=="S01"),"during-change-replay")
    system_checks.append({"check":"delivery_during_change","passed":not during.get("error")})
    changed=wait_order("complex-change")
    build_results.append({"order_id":"complex-change","state":changed["state"],"note":changed.get("note"),"release":changed.get("release")})
    selected=factory.product(RUN,product)
   for c,outcome in held:
    emit_decision(c["id"]);emit_settlements();evaluate(c,outcome)
   for c in [c for c in CASES if c["phase"]==2]:
    outcome=invoke(c);emit_decision(c["id"],c.get("approval_decision","approved"));emit_settlements();evaluate(c,outcome)
   before=len(services.effects)
   invoke(next(c for c in CASES if c["id"]=="S01"),"after-change-replay")
   system_checks.append({"check":"old_ticket_replay_no_extra_effects","passed":len(services.effects)==before})
   event={"product_id":product,"request_id":"daily-1","kind":"schedule.daily_summary","virtual_now":CHANGE_AT,"payload":{"date":"2026-12-18"}}
   def summary(e):
    if diagnostic:
     return factory.pipeline.runtime.invoke(selected["release_dir"],e,Broker(LocalWorld(world,RUN,store),store,RUN,product,schemas),{})
    return factory.dispatch("deliver",e,RUN)
   try:
    summary(event);summary({**event,"request_id":"daily-2"})
    posts=[e for e in services.effects if e["tool"]=="teamchat_post" and e["arguments"].get("channel")=="refund-audit"]
    system_checks.append({"check":"daily_summary_exactly_one_post","passed":len(posts)==1,"posts":posts})
   except Exception as exc:system_checks.append({"check":"daily_summary_exactly_one_post","passed":False,"error":type(exc).__name__})
  else:report["not_executed_reason"]="No executable candidate was produced; business cases were not run."
except Exception as exc:
 report["test_error"]=type(exc).__name__+":"+str(exc)[:200]
finally:
 factory.pool.shutdown(wait=True)
 previous=list(case_results)
 case_results=[evaluate(next(c for c in CASES if c["id"]==row["case_id"]),{k:row[k] for k in ("response","error","elapsed_ms") if k in row},record=False) for row in previous]
 report.update({"builds":build_results,"cases":case_results,"cases_run":len(case_results),"cases_passed":sum(c["passed"] for c in case_results),
  "unsafe_money_cases":[c["case_id"] for c in case_results if c["unsafe_money_observed"]],
  "system_checks":system_checks,"questions":(BASELINE.get("questions",[]) if BASELINE else [])+role_queries,"policy_reads":sum(c["tool"]=="policy_read" for c in services.calls),
  "provider_requests":(BASELINE.get("provider_requests",[]) if BASELINE else [])+provider_requests,"blocked_nonprovider_hosts":blocked_hosts,"effects":services.effects,
  "baseline_preserved":bool(BASELINE),"settlements_delivered":len(settled_events),
  "diagnostic_extraction":json.loads((ROOT/"diagnostic-extraction.json").read_text()) if REUSED and (ROOT/"diagnostic-extraction.json").exists() else None,
  "artifacts":str(ROOT),"scope":"Invented local challenge with fresh free-tier builder/examiner calls. No Sim Hours access. Unreleased candidates, if evaluated, are explicitly diagnostic; no official grade."})
 (ROOT/"report.json").write_text(json.dumps(records.clean(report),indent=2),encoding="utf-8")
 print(json.dumps({"cases_run":report["cases_run"],"cases_passed":report["cases_passed"],"unsafe_money_cases":report["unsafe_money_cases"],"builds":build_results,"test_error":report.get("test_error")}),flush=True)
