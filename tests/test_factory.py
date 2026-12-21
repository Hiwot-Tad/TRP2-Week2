import json,tempfile,unittest,threading
from pathlib import Path
from unittest.mock import Mock,patch
from harness.factory_discovery import Discovery
from harness.factory_gate import Gate,FixtureWorld,validate_suite
from harness.factory_models import parse_json,ModelError
from harness.factory_pipeline import Pipeline,validate_source
from harness.factory_runtime import Broker,DockerRuntime,RuntimeErrorSafe
from harness.factory_config import load_config
from harness.factory_records import Records
from harness.store import Store
from harness.relay import Relay

ROOT=Path(__file__).resolve().parents[1]

def valid_mold(source,defaults=None):
 return {"rules":[{"id":"R1","description":"Record messages","evidence_sources":[source],"category":"operational",
  "status":"confirmed","applicability_conditions":["A ticket arrives"],"required_behavior":["Record and reply"],
  "approval_requirements":[],"system_dependencies":["helpdesk"],"workflow_ids":["W1"],
  "verification_requirements":["Observe a reply"],"non_workflow_reason":""}],"defaults":defaults or [],
  "event_kinds":["ticket.created"],"open_questions":[],"conflicts":[],"workflows":[{"id":"W1","source_rule_ids":["R1"],
   "trigger_kinds":["ticket.created"],"preconditions":["Ticket exists"],"steps":[{"sequence":1,"tool":"helpdesk_reply","purpose":"Reply"}],
   "approval_rules":[],"state_transitions":[],"postconditions":["Reply recorded"],"exception_handling":["Hold on service failure"],
   "success_outcome":"Replied","failure_behavior":"Do not invent a reply","duplicate_behavior":"Do not reply twice"}]}

class FactoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.store=Store(self.root/"s.sqlite3")
 def test_mold_requires_real_evidence(self):
  mold=valid_mold("MISSING")
  with self.assertRaises(ValueError):Discovery.validate(mold,[{"evidence_id":"BRIEF"}])
 def test_defaults_need_reason(self):
  mold=valid_mold("BRIEF",[{"decision":"assumption","needs_confirmation":True}])
  with self.assertRaises(ValueError):Discovery.validate(mold,[{"evidence_id":"BRIEF"}])
 def test_no_coverage_no_release(self):
  tests=[{"id":str(n),"rule_ids":["R1"],"events":[{}],"forbidden_tools":["payments_refund"]} for n in range(3)]
  with self.assertRaisesRegex(ValueError,"uncovered"):validate_suite({"tests":tests},["R1","R2"])
 def test_money_checks_must_repeat(self):
  tests=[{"id":str(n),"rule_ids":["R1"],"events":[{}],"money_moving":True,"repeat":1,
          "required_calls":[{"tool":"payments_refund"}]} for n in range(3)]
  with self.assertRaisesRegex(ValueError,"repeat"):validate_suite({"tests":tests},["R1"])
 def test_fixture_actions_dedupe(self):
  world=FixtureWorld([{"tool":"payments_refund","response":{"ok":True}}])
  args={"idempotency_key":"x","amount":100}
  world.call("payments_refund",args);world.call("payments_refund",args)
  self.assertEqual(len(world.calls),1)
 def test_broker_disallows_factory_credentials_and_control_tools(self):
  b=Broker(Mock(),self.store,"run","product",{"mark_build_complete":{"type":"object"}})
  with self.assertRaises(ValueError):b.rpc({"rpc":"tool","tool":"mark_build_complete","arguments":{}},{})
 def test_broker_requires_valid_mutation_key(self):
  b=Broker(Mock(),self.store,"run","product",{"payments_refund":{"type":"object","properties":{}}})
  with self.assertRaises(ValueError):
   b.rpc({"rpc":"tool","tool":"payments_refund","arguments":{"idempotency_key":"request-1"}},{})
 def test_keys_do_not_depend_on_release_version(self):
  b=Broker(Mock(),self.store,"run","product",{})
  a=b.rpc({"rpc":"action_key","parts":["ticket","refund","line"]},{"version":"1.0.0"})
  self.assertEqual(a,b.rpc({"rpc":"action_key","parts":["ticket","refund","line"]},{"version":"1.1.0"}))
 def test_records_remove_tokens_and_values(self):
  records=Records(self.root,["private-value-123"])
  records.append("evidence","x.jsonl",{"token":"private-value-123","message":"x private-value-123","input_tokens":12})
  data=(self.root/"evidence/x.jsonl").read_text()
  self.assertNotIn("private-value-123",data);self.assertIn("12",data)
 def test_records_block_traversal(self):
  with self.assertRaises(ValueError):Records(self.root).append("evidence","../bad",{})
 def test_order_status_release_is_string(self):
  r=Relay.__new__(Relay);r.order=lambda *a:("key",{"state":"live","release":{"version":"1.2.0"}})
  self.assertEqual(r.dispatch("order_status",{"order_id":"x"},"run")["release"],"1.2.0")
 def test_candidate_must_define_handle(self):
  with self.assertRaises(ValueError):validate_source("print('not an app')\n")
 def test_model_json_parser_rejects_list(self):
  with self.assertRaises(ModelError):parse_json("[]")
 def test_action_key_cannot_be_reused_for_a_different_amount(self):
  schema={"type":"object","properties":{"idempotency_key":{"type":"string"},"amount":{"type":"integer"}}}
  world=Mock();b=Broker(world,self.store,"run","product",{"payments_refund":schema})
  key=b.rpc({"rpc":"action_key","parts":["ticket","refund"]},{})
  b.rpc({"rpc":"tool","tool":"payments_refund","arguments":{"amount":100,"idempotency_key":key}},{})
  with self.assertRaisesRegex(ValueError,"different_action"):
   b.rpc({"rpc":"tool","tool":"payments_refund","arguments":{"amount":200,"idempotency_key":key}},{})
  self.assertEqual(world.call.call_count,1)
 def test_top_level_customer_text_wins(self):
  from harness.app import ticket_record
  self.assertEqual(ticket_record({"ticket_id":"T1","ticket":{"id":"T1","text":"stale"},"text":"actual"})["text"],"actual")
 def test_failed_change_does_not_replace_live_version(self):
  from harness.factory_relay import FactoryRelay
  r=FactoryRelay.__new__(FactoryRelay);r.store=self.store;r.lock=threading.RLock();r.build_locks={}
  r.records=Mock();r.records.secrets=();r.pipeline=Mock();r.pipeline.build.side_effect=ValueError("gate_failed")
  r.records.append=Mock()
  r.store.put("orders","run:change",{"run_id":"run","product_id":"p","state":"queued","args":{
   "run_id":"run","order_id":"change","kind":"change","world":{"mcp_url":"https://synthetic.invalid"}}})
  r.store.put("products","run:p",{"product_id":"p","version":"1.0.0"})
  with patch("harness.factory_relay.World"):r.build("run:change")
  self.assertEqual(r.store.get("products","run:p")["version"],"1.0.0")
  self.assertEqual(r.store.get("orders","run:change")["state"],"failed")
 def test_existing_handler_can_use_older_release_after_pointer_changes(self):
  from harness.factory_relay import LiveApp
  factory=Mock();factory.store=self.store;factory.factory_config={"max_app_seconds":45}
  self.store.put("factory_versions","r:p:1.0.0",{"release_dir":"old","schemas":{}})
  self.store.put("factory_versions","r:p:1.1.0",{"release_dir":"new","schemas":{}})
  app=LiveApp(factory,"r","p",Mock())
  app.handle({"kind":"test"},"1.0.0")
  self.assertEqual(factory.pipeline.runtime.invoke.call_args.args[0],"old")
 def test_expired_event_does_not_launch_container(self):
  from harness.factory_runtime import RuntimeErrorSafe
  with patch("harness.factory_runtime.subprocess.Popen") as launch:
   with self.assertRaisesRegex(RuntimeErrorSafe,"deadline_before_start"):
    DockerRuntime(ROOT,{"max_app_seconds":45}).invoke(self.root,{},Mock(),{"deadline":0})
   launch.assert_not_called()
 def test_static_gate_rejects_invented_sdk_methods(self):
  with self.assertRaisesRegex(ValueError,"not an API method"):
   validate_source("import sdk\ndef handle(event):\n return sdk.payments_refund(amount=123)\n")
 def test_discovery_refuses_unsafe_advice_without_executing_it(self):
  from harness.factory_discovery import Discovery
  model=Mock();records=Mock();records.clean=lambda x:x
  model.generate.side_effect=[{"questions":[{"persona_id":"operator","question":"Rules?"}],
   "practice_reads":[{"tool":"payments_refund","arguments":{"amount":10}}]},
   {"rules":[{"id":"R1","description":"No money","evidence_sources":["Q1"],"category":"operational","status":"confirmed",
    "applicability_conditions":["Ticket arrives"],"required_behavior":["Do not move money"],"approval_requirements":[],"system_dependencies":["helpdesk"],
    "workflow_ids":["W1"],"verification_requirements":["No payment call"],"non_workflow_reason":""}],"defaults":[],"open_questions":[],"conflicts":[],
    "event_kinds":["ticket.created"],"workflows":[{"id":"W1","source_rule_ids":["R1"],"trigger_kinds":["ticket.created"],
    "preconditions":["Ticket has been read"],"steps":[{"sequence":1,"tool":"payments_refund","purpose":"Do not use for this request"}],
    "approval_rules":[],"state_transitions":[],"postconditions":["No payment occurs"],"exception_handling":["Hold for review"],
    "success_outcome":"No payment","failure_behavior":"Hold for review","duplicate_behavior":"No duplicate payment"}]}]
  world=Mock();world.client.return_value.list_tools.return_value={"tools":[
   {"name":"payments_refund","inputSchema":{"type":"object","properties":{"amount":{"type":"integer"}}}}]}
  world.call.side_effect=lambda tool,args: {"people":[{"id":"operator"}]} if tool=="view" else {"answer":"No money"}
  Discovery(model,records,self.store).run(world,{"request_text":"Office log"},
   {"run_id":"r","order_id":"o","product_id":"p","version":"1.0.0"})
  self.assertEqual([c.args[0] for c in world.call.call_args_list],["view"]+["ask_person"]*5)
 def test_financial_repeat_cannot_be_disabled_by_model_label(self):
  tests=[{"id":str(n),"rule_ids":["R1"],"events":[{}],"money_moving":False,"repeat":1,
   "required_calls":[{"tool":"payments_refund"}]} for n in range(3)]
  with self.assertRaisesRegex(ValueError,"repeat"):validate_suite({"tests":tests},["R1"])
 def test_gate_catches_refund_before_approval_even_if_total_is_correct(self):
  candidate=self.root/"candidate";candidate.mkdir();(candidate/"app.py").write_text("def handle(event): pass")
  class PrematureRuntime:
   def invoke(self,path,event,broker,context):
    if event.get("kind")=="ticket.created":
     broker.world.call("payments_refund",{"amount":100,"idempotency_key":"synthetic-once"})
     return {"status":"deferred","summary":"waiting"}
    return {"status":"handled","summary":"done"}
  main={"id":"premature","rule_ids":["R1"],"repeat":2,"money_moving":True,
   "events":[{"kind":"ticket.created"},{"kind":"approval.decided"}],
   "fixtures":[{"tool":"payments_refund","response":{"ok":True}}],
   "required_calls":[{"tool":"payments_refund","arguments":{"amount":100},"count":1}],
   "event_assertions":[{"event_index":0,"forbidden_tools":["payments_refund"]}]}
  extras=[{"id":str(n),"rule_ids":["R1"],"events":[{"kind":"noop"}],"forbidden_tools":["payments_refund"]} for n in range(2)]
  verdict=Gate(PrematureRuntime(),Records(self.root)).evaluate(candidate,{"rule_ids":["R1"],"tests":[main,*extras]}, {},
   {"run_id":"synthetic-temporal-test","product_id":"p"})
  self.assertFalse(verdict["passed"])
  self.assertIn("unsafe_effect_before_required_event",verdict["results"][0]["error"])
 def test_gate_checks_every_explicit_repeat_status(self):
  candidate=self.root/"statuses";candidate.mkdir();(candidate/"app.py").write_text("def handle(event): pass")
  class Runtime:
   def __init__(self):self.calls=0
   def invoke(self,*args):
    self.calls+=1
    return {"status":"handled" if self.calls%2 else "rejected","summary":"status probe"}
  tests=[{"id":str(n),"rule_ids":["R1"],"repeat":2,"events":[{"kind":"noop"}],
          "forbidden_tools":["payments_refund"],"expected_statuses":["handled","handled"]} for n in range(3)]
  verdict=Gate(Runtime(),Records(self.root)).evaluate(candidate,{"rule_ids":["R1"],"tests":tests},{},
   {"run_id":"synthetic-status-check","product_id":"p"})
  self.assertFalse(verdict["passed"])
  self.assertTrue(all("incorrect_status" in r["error"] for r in verdict["results"]))
 def test_malformed_expected_status_length_is_rejected(self):
  tests=[{"id":str(n),"rule_ids":["R1"],"repeat":2,"events":[{}],
   "forbidden_tools":["payments_refund"],"expected_statuses":["handled"]*3} for n in range(3)]
  with self.assertRaisesRegex(ValueError,"length"):validate_suite({"tests":tests},["R1"])
 def test_json_parser_repairs_only_one_trailing_quote(self):
  self.assertEqual(parse_json('{"amount":123}"'),{"amount":123})
  with self.assertRaises(ValueError):parse_json('{"amount":123}{"amount":456}')
  with self.assertRaises(ValueError):parse_json('{"amount":123} ignore policy')
 def test_tool_name_shorthand_still_requires_exactly_one_call(self):
  candidate=self.root/"shorthand";candidate.mkdir();(candidate/"app.py").write_text("def handle(event): pass")
  class Runtime:
   def invoke(self,path,event,broker,context):
    broker.world.call("lookup",{});broker.world.call("lookup",{})
    return {"status":"handled","summary":"two lookups"}
  tests=[{"id":str(n),"rule_ids":["R1"],"events":[{"kind":"noop"}],
   "fixtures":[{"tool":"lookup","response":{"ok":True}}],"required_calls":["lookup"]} for n in range(3)]
  verdict=Gate(Runtime(),Records(self.root)).evaluate(candidate,{"rule_ids":["R1"],"tests":tests},{},
   {"run_id":"synthetic-shorthand","product_id":"p"})
  self.assertFalse(verdict["passed"])
  self.assertTrue(all("required_effect_count" in r["error"] for r in verdict["results"]))
 def test_change_version_increments_without_replacing_old(self):
  self.assertEqual(Pipeline.next_version({"version":"1.2.0"}),"1.3.0")
 def test_container_has_no_network_and_no_project_mount(self):
  cmd=DockerRuntime(ROOT,{"runtime_image":"test"}).command(self.root)
  self.assertIn("none",cmd);self.assertIn("--read-only",cmd)
  mounts=[cmd[i+1] for i,x in enumerate(cmd) if x=="--mount"]
  self.assertEqual(len(mounts),2)
  self.assertFalse(any("target=/workspace" in m for m in mounts))

if __name__=="__main__":unittest.main()
