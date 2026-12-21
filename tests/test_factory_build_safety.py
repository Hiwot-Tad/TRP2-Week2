"""Mocked pipeline/release tests; no Docker, keys, real orders or network."""
import copy,json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from harness.factory_pipeline import Pipeline,validate_source,gate_failure_summary
from harness.factory_relay import FactoryRelay
from harness.factory_records import Records
from harness.factory_gate import Gate
from harness.factory_models import StructuredOutputError,ModelTransientError
from harness.factory_validation import ValidationError
from harness.store import Store

SOURCE="def handle(event):\n return {'status':'handled','summary':'done'}\n"
ROOT=Path(__file__).resolve().parents[1]

def builder_output(source=SOURCE):
 return {"app_source":source,"implementation_plan":[{"workflow_id":"W1","handler_name":"handle",
  "trigger_kinds":["ticket.created"],"operations":["helpdesk_get_ticket"]}]}

class BuildSafetyTests(unittest.TestCase):
 def setUp(self):
  self.guard=patch("socket.socket.connect",side_effect=AssertionError("network prohibited"));self.guard.start();self.addCleanup(self.guard.stop)
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.store=Store(self.root/"test.sqlite3");self.records=Records(self.root)
 def test_empty_return_handler_rejected(self):
  with self.assertRaisesRegex(ValueError,"unfinished_function"):validate_source("def handle(event):\n return None # unfinished\n")
 def test_incompatible_handle_signature_rejected(self):
  with self.assertRaisesRegex(ValueError,"accept_one_event"):validate_source("def handle(event, required_extra):\n return {'status':'handled'}\n")
 def test_executable_ellipsis_rejected(self):
  with self.assertRaisesRegex(ValueError,"ellipsis"):validate_source("def handle(event):\n if event or ...: return {'status':'handled'}\n")
 def test_docstring_pass_handler_rejected(self):
  with self.assertRaisesRegex(ValueError,"unfinished_function"):
   validate_source(SOURCE+"def _handle_pending(event):\n 'Later'\n pass\n")
 def test_only_todo_handler_rejected(self):
  with self.assertRaises(ValueError):validate_source("def handle(event):\n # TODO implement\n pass\n")
 def test_missing_handler_rejected(self):
  with self.assertRaisesRegex(ValueError,"missing_referenced_handler"):validate_source("def handle(event):\n return _handle_job(event)\n")
 def test_not_implemented_rejected(self):
  with self.assertRaisesRegex(ValueError,"unfinished_function"):validate_source("def handle(event):\n raise NotImplementedError('later')\n")
 def test_explicitly_simplified_business_logic_comment_rejected(self):
  for comment in ("# For simplicity, use the current address", "# Simplified check: assume no photo", "# In a real implementation, check the approval"):
   with self.subTest(comment=comment):
    with self.assertRaisesRegex(ValueError,"implementation_shortcut_comment"):
     validate_source("def handle(event):\n "+comment+"\n return {'status':'handled','summary':'done'}\n")
 def test_saved_shortcut_candidate_is_rejected_before_gate(self):
  source="def handle(event):\n # For simplicity, skip the exact eligibility rule\n return {'status':'handled','summary':'done'}\n"
  with self.assertRaisesRegex(ValueError,"implementation_shortcut_comment"):validate_source(source)
 def test_harmless_comment_and_type_annotation_allowed(self):
  source="def handle(event: tuple[str, ...]):\n # TODO improve wording ...\n return {'status':'handled','summary':'done'}\n"
  self.assertEqual(validate_source(source),source)
 def test_legitimate_conditional_human_escalation_allowed(self):
  source="def handle(event):\n if event.get('requires_person'):\n  return {'status':'handled','summary':'Transferred to a person'}\n return {'status':'handled','summary':'Recorded'}\n"
  self.assertEqual(validate_source(source),source)
 def relay(self):
  r=FactoryRelay.__new__(FactoryRelay);r.store=self.store;r.lock=threading.RLock();r.build_locks={}
  r.records=self.records;r.pipeline=Mock()
  r.store.put("orders","r:change",{"run_id":"r","product_id":"p","state":"queued","args":{"run_id":"r","order_id":"change","kind":"change","world":{"mcp_url":"https://offline.invalid"}}})
  r.store.put("products","r:p",{"product_id":"p","version":"1.0.0"})
  return r
 def test_failed_candidate_preserves_live_and_never_notifies(self):
  r=self.relay();r.pipeline.build.side_effect=ValidationError("builder:correction_limit")
  with patch("harness.factory_relay.World") as world:r.build("r:change")
  world.return_value.call.assert_not_called();self.assertEqual(r.product("r","p")["version"],"1.0.0")
  self.assertEqual(r.store.get("orders","r:change")["state"],"failed")
 def test_interrupted_build_stops_before_release_or_service_calls(self):
  p=self.pipeline([]);state=self.root/".state";state.mkdir(exist_ok=True)
  (state/"STOP-r").write_text("stop",encoding="utf-8")
  with self.assertRaisesRegex(ValueError,"run_killed"):p.build(self.args,"p",Mock(),Mock())
  p.runtime.preflight.assert_not_called();p.discovery.run.assert_not_called();p.repos.commit.assert_not_called()
 def test_notification_failure_keeps_checked_version_and_retry_does_not_rebuild(self):
  r=self.relay();r.pipeline.build.return_value={"product_id":"p","version":"1.1.0","commit_sha":"a"*40,"schemas":{},"release_dir":"unused"}
  with patch("harness.factory_relay.World") as world:
   world.return_value.call.side_effect=[RuntimeError("offline notification failure"),{"seq":1}]
   r.build("r:change")
   self.assertEqual(r.product("r","p")["version"],"1.1.0")
   self.assertEqual(r.store.get("orders","r:change")["stage"],"release_ack_pending")
   r.build("r:change")
  self.assertEqual(r.pipeline.build.call_count,1);self.assertEqual(r.store.get("orders","r:change")["state"],"live")
 def test_pending_notification_never_rolls_back_newer_version(self):
  r=self.relay()
  record=r.store.get("orders","r:change");record.update(stage="release_ack_pending",release={"version":"1.1.0"});r.store.put("orders","r:change",record)
  r.store.put("products","r:p",{"product_id":"p","version":"1.2.0"})
  with patch("harness.factory_relay.World") as world:r.build("r:change")
  self.assertEqual(r.product("r","p")["version"],"1.2.0");r.pipeline.build.assert_not_called();world.return_value.call.assert_not_called()
 def pipeline(self,responses):
  (self.root/"runtime").mkdir()
  for name in ("sdk.py","worker.py"):(self.root/"runtime"/name).write_text((ROOT/"runtime"/name).read_text())
  models=Mock();models.generate.side_effect=responses
  p=Pipeline(self.root,{"max_build_attempts":2},models,self.records,self.store)
  p.runtime=Mock();p.runtime.invoke.return_value={"status":"handled","summary":"healthy"}
  p.discovery=Mock();p.discovery.run.return_value=({"version":"1.0.0","rules":[{"id":"R1"}],"workflows":[{"id":"W1","source_rule_ids":["R1"],"trigger_kinds":["ticket.created"],"steps":[{"sequence":1,"tool":"helpdesk_get_ticket"}]}]},
   {"helpdesk_get_ticket":{"type":"object","required":["ticket_id"],"properties":{"ticket_id":{"type":"string"}}}},[])
  p.repos=Mock();p.repos.prepare.return_value=("local-repo",None,1);p.repos.commit.return_value="a"*40
  self.args={"run_id":"r","order_id":"o","kind":"new_product"}
  return p
 def suite(self):
  return {"rule_ids":["R1"],"workflow_ids":["W1"],"tests":[{"id":str(i),"rule_ids":["R1"],"workflow_ids":["W1"],
          "events":[{"kind":"ticket.created","payload":{"ticket_id":"T1"}}],
          "required_calls":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}}]} for i in range(3)]}
 def test_valid_candidate_continues_existing_release_pipeline(self):
  p=self.pipeline([self.suite(),builder_output()])
  with patch("harness.factory_pipeline.Gate") as gate,patch.object(p,"mutations") as mutations:
   gate.return_value.evaluate.return_value={"passed":True,"suite_sha256":"hash","results":[]}
   release=p.build(self.args,"p",Mock(),Mock())
  self.assertEqual(release["version"],"1.0.0");p.repos.commit.assert_called_once();mutations.assert_called_once();p.runtime.invoke.assert_called_once()
 def test_malformed_builder_repaired_inside_pipeline(self):
  p=self.pipeline([self.suite(),StructuredOutputError("response:invalid_json_object"),builder_output()])
  with patch("harness.factory_pipeline.Gate") as gate,patch.object(p,"mutations"):
   gate.return_value.evaluate.return_value={"passed":True,"suite_sha256":"hash","results":[]}
   p.build(self.args,"p",Mock(),Mock())
  self.assertEqual(p.models.generate.call_count,3);p.repos.commit.assert_called_once()
 def test_application_retry_resumes_compatible_discovery_and_examiner_checkpoints(self):
  p=self.pipeline([self.suite(),ModelTransientError("temporary provider 503"),builder_output()])
  with patch("harness.factory_pipeline.Discovery.validate"),patch.object(p,"mutations"):
   with self.assertRaisesRegex(ModelTransientError,"temporary provider 503"):
    p.build(self.args,"p",Mock(),Mock())
   checkpoint=p._checkpoint_path({"run_id":"r","order_id":"o","product_id":"p"},"discovery")
   self.assertTrue(checkpoint.is_file())
   changed={**self.args,"request_text":"Different request"}
   signature=p._checkpoint_signature(changed,{"run_id":"r","order_id":"o","product_id":"p","version":"1.0.0","change_kind":"new_product"},None,"builder")
   self.assertIsNone(p._load_discovery_checkpoint(changed,{"run_id":"r","order_id":"o","product_id":"p","version":"1.0.0","change_kind":"new_product"},None,signature))
   with patch("harness.factory_pipeline.Gate") as gate:
    gate.return_value.evaluate.return_value={"passed":True,"suite_sha256":"hash","results":[]}
    release=p.build(self.args,"p",Mock(),Mock())
  self.assertEqual(release["version"],"1.0.0")
  self.assertEqual(p.discovery.run.call_count,1)
  self.assertEqual(p.models.generate.call_count,3)
  records=[json.loads(line) for line in (self.root/"evidence/factory-checkpoints.jsonl").read_text(encoding="utf-8").splitlines()]
  self.assertIn(("discovery","resumed"),[(row.get("kind"),row.get("outcome")) for row in records])
  self.assertIn(("examiner","resumed"),[(row.get("kind"),row.get("outcome")) for row in records])
 def test_unfinished_candidate_never_reaches_exam_or_commit(self):
  p=self.pipeline([self.suite(),builder_output("def handle(event):\n pass # unfinished\n"),builder_output("def handle(event):\n pass # unfinished\n")])
  with patch("harness.factory_pipeline.Gate") as gate:
   with self.assertRaisesRegex(ValueError,"repair_budget"):p.build(self.args,"p",Mock(),Mock())
  gate.return_value.evaluate.assert_not_called();p.repos.commit.assert_not_called()
 def test_examiner_rejection_blocks_release(self):
  p=self.pipeline([self.suite(),builder_output(),builder_output()])
  with patch("harness.factory_pipeline.Gate") as gate:
   gate.return_value.evaluate.return_value={"passed":False,"suite_sha256":"hash","results":[{"rule_ids":["R1"],"error":"missing_effect","passed":False}]}
   with self.assertRaisesRegex(ValueError,"repair_budget"):p.build(self.args,"p",Mock(),Mock())
  p.repos.commit.assert_not_called();self.assertEqual(gate.return_value.evaluate.call_count,2)
 def test_ambiguous_missing_fixture_proposal_cannot_auto_pass_gate(self):
  p=self.pipeline([self.suite(),builder_output()]);p.config["max_build_attempts"]=1
  repaired=copy.deepcopy(self.suite())
  repaired["tests"][0]["fixtures"]=[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"},"response":{"ticket_id":"T1","text":"synthetic"}}]
  with patch("harness.factory_pipeline.Gate") as gate,patch.object(p,"repair_examiner_fixtures",return_value=repaired) as repair:
   gate.return_value.evaluate.return_value={"passed":False,"suite_sha256":"hash","results":[
    {"test_id":"0","rule_ids":["R1"],"passed":False,"error":"RuntimeErrorSafe:app_RuntimeError",
     "diagnostics":["fixture_not_provided"],"missing_fixtures":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T1"}}],
     "failure_classifications":["missing_fixture_coverage"]}]}
   with self.assertRaisesRegex(ValueError,"independent_gate_failed"):p.build(self.args,"p",Mock(),Mock())
  repair.assert_called_once();self.assertEqual(gate.return_value.evaluate.call_count,1);p.repos.commit.assert_not_called()
  private=self.root/".state"/"examiner"/"p"/"o"
  self.assertTrue((private/"suite-proposal-v1.json").exists())
  self.assertFalse(json.loads((private/"suite.json").read_text(encoding="utf-8"))["tests"][0].get("fixtures"))
 def test_gate_failure_diagnostics_exclude_private_case_content(self):
  result=gate_failure_summary({"results":[{"test_id":"private-case-7","rule_ids":["R2"],"passed":False,
    "error":"ValueError:incorrect_event_effect_order","diagnostics":["fixture_not_provided"],
    "fixtures":[{"secret":"must-not-leak"}],"outputs":[{"expected":"must-not-leak"}],
    "missing_fixtures":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"private-ticket"},"secret":"must-not-leak"}],
    "failure_classifications":["fixture_argument_mismatch"]}]})
  self.assertEqual(result["failed_rule_ids"],["R2"])
  self.assertEqual(result["error_counts"],{"incorrect_event_effect_order":1})
  self.assertEqual(result["diagnostic_counts"],{"fixture_not_provided":1})
  self.assertEqual(result["failure_classification_counts"],{"fixture_argument_mismatch":1})
  self.assertEqual(result["missing_fixture_tools"],["helpdesk_get_ticket"])
  self.assertNotIn("private-case-7",json.dumps(result));self.assertNotIn("must-not-leak",json.dumps(result))
  self.assertNotIn("private-ticket",json.dumps(result))
 def test_all_escalation_app_cannot_pass_required_ordinary_effect(self):
  candidate=self.root/"app";candidate.mkdir();(candidate/"app.py").write_text(SOURCE)
  class AlwaysEscalates:
   def invoke(self,*args):return {"status":"handled","summary":"Escalated everything"}
  suite=self.suite()
  verdict=Gate(AlwaysEscalates(),self.records).evaluate(candidate,suite,{}, {"run_id":"offline","product_id":"p"})
  self.assertFalse(verdict["passed"]);self.assertTrue(all("required_effect_count" in x["error"] for x in verdict["results"]))

if __name__=="__main__":unittest.main()
