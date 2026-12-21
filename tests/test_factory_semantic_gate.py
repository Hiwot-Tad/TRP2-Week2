"""Observable semantic-gate tests using only synthetic cases and service schemas."""
import tempfile
import unittest
from pathlib import Path
from harness.factory_gate import Gate
from harness.factory_runtime import RuntimeErrorSafe
from harness.factory_records import Records
from harness.store import fingerprint


SCHEMAS={
 "helpdesk_get_ticket":{"type":"object","required":["ticket_id"],"properties":{"ticket_id":{"type":"string"}},
                        "outputSchema":{"type":"object","required":["ticket_id","text"],"properties":{"ticket_id":{"type":"string"},"text":{"type":"string"}}}},
 "helpdesk_reply":{"type":"object","required":["ticket_id","text","idempotency_key"],"properties":{"ticket_id":{"type":"string"},"text":{"type":"string"},"idempotency_key":{"type":"string"}}}}
SCHEMAS["policy_list"]={"type":"object","properties":{},"outputSchema":{"type":"object"}}
SCHEMAS["helpdesk_search"]={"type":"object","required":["query"],"properties":{"query":{"type":"string"}},"outputSchema":{"type":"object"}}
SCHEMAS["teamchat_post"]={"type":"object","required":["channel","text","idempotency_key"],
 "properties":{"channel":{"type":"string"},"text":{"type":"string"},"idempotency_key":{"type":"string"}},
 "outputSchema":{"type":"object","required":["ok"],"properties":{"ok":{"type":"boolean"}}}}


class ScriptRuntime:
 def __init__(self,steps=(),status="handled",crash=False):self.steps=steps;self.status=status;self.crash=crash
 def invoke(self,release,event,broker,context):
  if self.crash:raise RuntimeErrorSafe("app_RuntimeError")
  for tool,args in self.steps:
   try:broker.rpc({"rpc":"tool","tool":tool,"arguments":dict(args)},context)
   except Exception as exc:
    context.setdefault("diagnostics",[]).append(str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
    raise RuntimeErrorSafe("app_RuntimeError") from None
  return {"status":self.status,"summary":"synthetic"}


class SemanticGateTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.records=Records(Path(self.tmp.name))
  self.context={"run_id":"synthetic-run","product_id":"synthetic-product"}
  self.candidate=Path(self.tmp.name)/"candidate";self.candidate.mkdir()
  (self.candidate/"app.py").write_text("def handle(event): return {'status':'handled','summary':'synthetic'}\n",encoding="utf-8")

 def suite(self,**test_changes):
  tests=[]
  for i in range(3):
   test={"id":"case-"+str(i),"rule_ids":["R1"],"events":[{"kind":"ticket.created","payload":{"ticket_id":"T1"}}],
         "required_calls":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}}],
         "fixtures":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"},"response":{"ticket_id":"T1","text":"hello"}}]}
   test.update(test_changes);tests.append(test)
  return {"rule_ids":["R1"],"tests":tests}

 def evaluate(self,runtime,suite,schemas=None):
  return Gate(runtime,self.records).evaluate(self.candidate,suite,schemas or SCHEMAS,self.context)

 def test_wrong_service_arguments_are_classified_and_fail_closed(self):
  verdict=self.evaluate(ScriptRuntime([("helpdesk_get_ticket",{"wrong":"T1"})]),self.suite())
  self.assertFalse(verdict["passed"])
  self.assertIn("invalid_service_arguments",verdict["results"][0]["failure_classifications"])

 def test_unsupported_operation_is_distinct_from_missing_fixture(self):
  verdict=self.evaluate(ScriptRuntime([("made_up_tool",{})]),self.suite())
  self.assertIn("unsupported_service_operation",verdict["results"][0]["failure_classifications"])
  self.assertNotIn("missing_fixture_coverage",verdict["results"][0]["failure_classifications"])

 def test_missing_fixture_for_schema_valid_call_remains_failed_and_ambiguous(self):
  suite=self.suite();suite["tests"][0]["fixtures"]=[]
  verdict=self.evaluate(ScriptRuntime([("helpdesk_get_ticket",{"ticket_id":"T1"})]),suite)
  result=verdict["results"][0]
  self.assertFalse(result["passed"])
  self.assertEqual(result["fixture_diagnostics"][0]["classification"],"missing_fixture_coverage")
  self.assertTrue(result["fixture_diagnostics"][0]["schema_valid"])
  self.assertIn("does not establish",result["fixture_diagnostics"][0]["uncertainty"])

 def test_existing_fixture_for_tool_with_different_arguments_is_mismatch(self):
  suite=self.suite();suite["tests"][0]["fixtures"][0]["arguments"]={"ticket_id":"T2"}
  verdict=self.evaluate(ScriptRuntime([("helpdesk_get_ticket",{"ticket_id":"T1"})]),suite)
  self.assertEqual(verdict["results"][0]["fixture_diagnostics"][0]["classification"],"fixture_argument_mismatch")

 def test_fixture_response_schema_mismatch_is_examiner_error(self):
  suite=self.suite();suite["tests"][0]["fixtures"][0]["response"]={"text":"missing id"}
  with self.assertRaisesRegex(ValueError,"fixture_response_schema_mismatch"):
   self.evaluate(ScriptRuntime(),suite)

 def test_wrong_action_order_fails_observable_sequence_check(self):
  suite=self.suite()
  for test in suite["tests"]:
   test["fixtures"]=[{"tool":"policy_list","arguments":{},"response":{}},
                     {"tool":"helpdesk_search","arguments":{"query":"T1"},"response":{}}]
   test["required_calls"]=["policy_list","helpdesk_search"]
   test["ordered_calls"]=["policy_list","helpdesk_search"]
  runtime=ScriptRuntime([("helpdesk_search",{"query":"T1"}),("policy_list",{})])
  verdict=self.evaluate(runtime,suite)
  self.assertFalse(verdict["passed"])
  self.assertIn("incorrect_action_order",verdict["results"][0]["failure_classifications"])

 def test_application_runtime_error_is_distinct(self):
  verdict=self.evaluate(ScriptRuntime(crash=True),self.suite())
  self.assertIn("application_runtime_error",verdict["results"][0]["failure_classifications"])

 def test_unexpected_status_is_reported(self):
  suite=self.suite()
  for test in suite["tests"]:test["expected_statuses"]=["handled"]
  verdict=self.evaluate(ScriptRuntime([("helpdesk_get_ticket",{"ticket_id":"T1"})],status="rejected"),suite)
  self.assertIn("unexpected_response_status",verdict["results"][0]["failure_classifications"])

 def test_duplicate_events_do_not_repeat_business_action(self):
  class DedupRuntime:
   def invoke(self,release,event,broker,context):
    if broker.rpc({"rpc":"state_get","key":"done"},context):return {"status":"handled","summary":"duplicate"}
    key=broker.rpc({"rpc":"action_key","parts":["ticket","T1","reply"]},context)
    broker.rpc({"rpc":"tool","tool":"helpdesk_reply","arguments":{"ticket_id":"T1","text":"received","idempotency_key":key}},context)
    broker.rpc({"rpc":"state_put","key":"done","value":True},context)
    return {"status":"handled","summary":"replied"}
  suite=self.suite()
  suite["tests"][0].update(repeat=2,required_calls=[{"tool":"helpdesk_reply","arguments":{"ticket_id":"T1","text":"received"},"count":1}],
      fixtures=[{"tool":"helpdesk_reply","arguments":{"ticket_id":"T1","text":"received"},"response":{"ok":True}}])
  verdict=self.evaluate(DedupRuntime(),suite)
  self.assertTrue(verdict["results"][0]["passed"])
  self.assertEqual(len(verdict["results"][0]["observed_calls"]),1)

 def test_scheduled_summary_case_executes_with_its_declared_fixture(self):
  suite=self.suite()
  action_key="fx-"+fingerprint(["examiner-"+self.context["run_id"],self.context["product_id"],["daily-summary","2026-12-18"]])[:48]
  for test in suite["tests"]:
   test["events"]=[{"kind":"schedule.daily_summary","payload":{"date":"2026-12-18"}}]
   args={"channel":"refund-audit","text":"Summary","idempotency_key":action_key}
   test["required_calls"]=[{"tool":"teamchat_post","arguments":args}]
   test["fixtures"]=[{"tool":"teamchat_post","arguments":args,"response":{"ok":True}}]
  class ScheduledRuntime:
   def invoke(self,release,event,broker,context):
    key=broker.rpc({"rpc":"action_key","parts":["daily-summary",event["payload"]["date"]]},context)
    broker.rpc({"rpc":"tool","tool":"teamchat_post","arguments":{"channel":"refund-audit","text":"Summary","idempotency_key":key}},context)
    return {"status":"handled","summary":"posted"}
  runtime=ScheduledRuntime()
  verdict=self.evaluate(runtime,suite)
  self.assertTrue(verdict["passed"],verdict)
  self.assertEqual(len(verdict["results"]),3)

 def test_state_transition_assertion_is_checked(self):
  class StateRuntime:
   def invoke(self,release,event,broker,context):
    broker.rpc({"rpc":"tool","tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}},context)
    broker.rpc({"rpc":"state_put","key":"ticket:T1","value":{"status":"processed"}},context)
    return {"status":"handled","summary":"processed"}
  suite=self.suite()
  for test in suite["tests"]:test["state_assertions"]=[{"key":"ticket:T1","expected":{"status":"processed"}}]
  verdict=self.evaluate(StateRuntime(),suite)
  self.assertTrue(verdict["passed"])
  suite["tests"][0]["state_assertions"][0]["expected"]={"status":"pending"}
  verdict=self.evaluate(StateRuntime(),suite)
  self.assertIn("incorrect_state_transition",verdict["results"][0]["failure_classifications"])


if __name__=="__main__":unittest.main()
