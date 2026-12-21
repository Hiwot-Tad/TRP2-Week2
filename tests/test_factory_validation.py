"""Offline validation tests: providers and world services are always mocked."""
import copy,json,socket,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from harness.factory_validation import BUILDER,PLAN,MOLD,MAX_PLAN_QUESTIONS,validate,tool_arguments,generate_validated,ValidationError
from harness.factory_pipeline import validate_implementation_plan
from harness.factory_models import Models,ModelError,StructuredOutputError,parse_json
from harness.factory_discovery import Discovery,_planned_questions,MOLD_SYSTEM,normalize_rule_workflow_mappings
from harness.factory_gate import validate_suite
from harness.factory_records import Records
from harness.store import Store

SOURCE="def handle(event):\n return {'status':'handled','summary':'ok'}\n"
BUILDER_VALUE={"app_source":SOURCE,"implementation_plan":[{"workflow_id":"W1","handler_name":"handle",
 "trigger_kinds":["ticket.created"],"operations":["helpdesk_reply"]}]}
MOLD_VALUE={"rules":[{"id":"R1","description":"Record messages","evidence_sources":["Q1"],
 "category":"operational","status":"confirmed","applicability_conditions":["A ticket arrives"],"required_behavior":["Read and answer it"],
 "approval_requirements":[],"system_dependencies":["helpdesk"],"workflow_ids":["W1"],
 "verification_requirements":["Observe one reply"],"non_workflow_reason":""}],"defaults":[],
 "event_kinds":["ticket.created"],"open_questions":[],"conflicts":[],"workflows":[{"id":"W1","source_rule_ids":["R1"],"trigger_kinds":["ticket.created"],
 "preconditions":["A ticket event is received"],"steps":[{"sequence":1,"tool":"helpdesk_reply","purpose":"Respond to the ticket"}],
 "approval_rules":[],"state_transitions":[],"postconditions":["Customer receives a response"],"exception_handling":["Leave open and report service failure"],
 "success_outcome":"Customer receives a response","failure_behavior":"Keep the ticket open and report the failure","duplicate_behavior":"Do not send a second reply"}]}
CONTEXT={"run_id":"offline","order_id":"order","product_id":"product","version":"1.0.0"}

class ValidationTests(unittest.TestCase):
 def setUp(self):
  self.network=patch("socket.socket.connect",side_effect=AssertionError("network prohibited"));self.network.start();self.addCleanup(self.network.stop)
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.records=Records(self.root);self.store=Store(self.root/"test.sqlite3")
 def test_explicit_rule_workflow_mapping_is_mirrored_without_inventing_links(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["rules"].append({**copy.deepcopy(MOLD_VALUE["rules"][0]),"id":"R2","workflow_ids":["W2"]})
  mold["workflows"].append({**copy.deepcopy(MOLD_VALUE["workflows"][0]),"id":"W2","source_rule_ids":["R1"]})
  mold["rules"].append({**copy.deepcopy(MOLD_VALUE["rules"][0]),"id":"R3","category":"informational","workflow_ids":[]})
  changes=normalize_rule_workflow_mappings(mold)
  by_rule={rule["id"]:rule for rule in mold["rules"]};by_workflow={wf["id"]:wf for wf in mold["workflows"]}
  self.assertEqual(by_rule["R2"]["workflow_ids"],["W2"])
  self.assertIn("R2",by_workflow["W2"]["source_rule_ids"])
  self.assertIn("W2",by_rule["R1"]["workflow_ids"])
  self.assertEqual(by_rule["R3"]["workflow_ids"],[])
  self.assertEqual(len(changes),2)
 def test_mapping_normalization_preserves_unknown_references_for_validation(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["workflow_ids"].append("W9")
  normalize_rule_workflow_mappings(mold)
  self.assertIn("W9",mold["rules"][0]["workflow_ids"])
 def test_mapping_normalization_leaves_wrong_typed_fields_for_schema_rejection(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["workflow_ids"]="W1"
  normalize_rule_workflow_mappings(mold)
  self.assertEqual(mold["rules"][0]["workflow_ids"],"W1")
 def generate(self,values):
  model=Mock();model.generate.side_effect=values
  result=generate_validated(model,"builder","contract","public input",CONTEXT,lambda x:validate(x,BUILDER,"builder"),"builder",self.records)
  return result,model
 def test_malformed_markdown_fence_is_structured_error(self):
  for text in ("```",'```json\n{"x":1}'):
   with self.assertRaises(StructuredOutputError):parse_json(text)
 def test_valid_output_one_call(self):
  result,model=self.generate([BUILDER_VALUE]);self.assertEqual(result["app_source"],SOURCE);self.assertEqual(model.generate.call_count,1)
 def test_parse_failure_corrected_once(self):
  result,model=self.generate([StructuredOutputError("response:invalid_json_object"),BUILDER_VALUE])
  self.assertEqual(model.generate.call_count,2);self.assertEqual(result["app_source"],SOURCE)
 def test_missing_field_corrected(self):
  _,model=self.generate([{}, BUILDER_VALUE]);self.assertEqual(model.generate.call_count,2)
 def test_wrong_type_rejected(self):
  invalid=copy.deepcopy(BUILDER_VALUE);invalid["app_source"]=42
  with self.assertRaisesRegex(ValidationError,"app_source:type expected=string actual=integer"):validate(invalid,BUILDER,"builder")
 def test_invalid_type_feedback_names_expected_and_actual_shape_without_echoing_value(self):
  invalid=copy.deepcopy(MOLD_VALUE);invalid["workflows"][0]["approval_rules"]="private-policy-text"
  with self.assertRaisesRegex(ValidationError,"approval_rules:type expected=array actual=string") as caught:
   validate(invalid,MOLD,"mold")
  self.assertNotIn("private-policy-text",str(caught.exception))
 def test_all_nested_type_errors_are_reported_in_one_validation_pass(self):
  invalid=copy.deepcopy(MOLD_VALUE)
  invalid["workflows"][0]["approval_rules"]="not-an-array"
  invalid["workflows"][0]["state_transitions"]={"from":"open"}
  with self.assertRaises(ValidationError) as caught:validate(invalid,MOLD,"mold")
  self.assertIn("approval_rules:type expected=array actual=string",str(caught.exception))
  self.assertIn("state_transitions:type expected=array actual=object",str(caught.exception))
 def test_builder_plan_must_cover_workflow_and_exact_order(self):
  output=copy.deepcopy(BUILDER_VALUE)
  validate(output,BUILDER,"builder");self.assertIs(validate_implementation_plan(output,MOLD_VALUE),output)
  for mutate,code in ((lambda x:x["implementation_plan"].clear(),"workflow_count"),
                      (lambda x:x["implementation_plan"][0].update(operations=["payments_refund"]),"operation_order"),
                      (lambda x:x["implementation_plan"][0].update(trigger_kinds=["schedule.daily_summary"]),"trigger_mismatch"),
                      (lambda x:x["implementation_plan"][0].update(handler_name="missing"),"handler_missing")):
   candidate=copy.deepcopy(BUILDER_VALUE);mutate(candidate)
   with self.subTest(code=code),self.assertRaisesRegex(ValidationError,code):validate_implementation_plan(candidate,MOLD_VALUE)
 def test_wrong_type_corrected(self):
  result,_=self.generate([{"app_source":[]},BUILDER_VALUE]);self.assertEqual(result["app_source"],SOURCE)
 def test_correction_limit_preserves_failures(self):
  model=Mock();model.generate.side_effect=[{},{},{}]
  with self.assertRaisesRegex(ValidationError,"correction_limit"):
   generate_validated(model,"builder","contract","public",CONTEXT,lambda x:validate(x,BUILDER,"builder"),"builder",self.records)
  self.assertEqual(model.generate.call_count,2)
  rows=[json.loads(x) for x in (self.root/"evidence/factory-validation.jsonl").read_text().splitlines()]
  self.assertEqual(len(rows),2);self.assertFalse(rows[-1]["exhausted"])
 def test_second_bounded_correction_can_repair_a_shape_drift(self):
  wrong=copy.deepcopy(BUILDER_VALUE);wrong["implementation_plan"][0]["operations"]="helpdesk_reply"
  result,model=self.generate([{},wrong,BUILDER_VALUE])
  self.assertEqual(result,BUILDER_VALUE);self.assertEqual(model.generate.call_count,3)
 def test_provider_error_not_retried_as_json(self):
  model=Mock();model.generate.side_effect=ModelError("quota")
  with self.assertRaises(ModelError):generate_validated(model,"builder","s","u",CONTEXT,lambda x:None,"builder",self.records)
  self.assertEqual(model.generate.call_count,1)
 def test_tool_args_required_and_type_checked(self):
  schemas={"policy_read":{"type":"object","required":["page_id"],"properties":{"page_id":{"type":"string"}}}}
  for invalid in ({},{"page_id":5}):
   with self.assertRaises(ValidationError):tool_arguments("policy_read",invalid,schemas)
  self.assertEqual(tool_arguments("policy_read",{"page_id":"public"},schemas),{"page_id":"public"})
 def test_unknown_tool_rejected(self):
  with self.assertRaisesRegex(ValidationError,"unknown_tool"):tool_arguments("invented",{}, {})
 def test_discovery_prioritizes_each_person_and_published_questions(self):
  people=[{"id":"care","suggested_questions":["What is the reply deadline?","What requires a handoff?"]},
          {"id":"kitchen","suggested_questions":[]}]
  plan={"questions":[{"persona_id":"care","question":"What is the reply deadline?"},
                     {"persona_id":"kitchen","question":"Which cutoffs apply?"}]}
  questions=_planned_questions(plan,people)
  self.assertEqual([q["persona_id"] for q in questions[:2]],["care","kitchen"])
  self.assertIn("What requires a handoff?",[q["question"] for q in questions])
  self.assertEqual(sum(q["question"]=="What is the reply deadline?" for q in questions),1)
  self.assertIn("Which cutoffs apply?",[q["question"] for q in questions])
 def test_discovery_question_plan_obeys_sixty_question_cap_and_keeps_each_person(self):
  people=[{"id":"one","suggested_questions":["Question "+str(i)+"?" for i in range(80)]},
          {"id":"two","suggested_questions":["Second person's required question?"]}]
  questions=_planned_questions({"questions":[]},people,60)
  self.assertEqual(len(questions),60)
  self.assertEqual({q["persona_id"] for q in questions},{"one","two"})
  self.assertEqual(questions[0]["question"],"Question 0?")
  self.assertIn("Second person's required question?",[q["question"] for q in questions])
 def test_mold_default_boolean_not_string(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["defaults"]=[{"decision":"x","reason":"unknown","needs_confirmation":"false"}]
  with self.assertRaises(ValidationError):Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_mold_default_requires_needs_confirmation_boolean(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["defaults"]=[{"decision":"pause","reason":"evidence is incomplete"}]
  with self.assertRaisesRegex(ValidationError,"needs_confirmation"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_mold_workflow_must_cover_rules_and_use_known_triggers_and_tools(self):
  evidence=[{"evidence_id":"Q1"}]
  valid=copy.deepcopy(MOLD_VALUE)
  Discovery.validate(valid,evidence,{"helpdesk_reply":{"type":"object"}})
  missing=copy.deepcopy(valid);missing["workflows"][0]["source_rule_ids"]=[]
  with self.assertRaises(ValidationError):Discovery.validate(missing,evidence,{"helpdesk_reply":{"type":"object"}})
  unknown_tool=copy.deepcopy(valid)
  with self.assertRaisesRegex(ValidationError,"workflow_unknown_tool"):
   Discovery.validate(unknown_tool,evidence,{"policy_read":{"type":"object"}})
  unknown_trigger=copy.deepcopy(valid);unknown_trigger["workflows"][0]["trigger_kinds"]=["invented.event"]
  with self.assertRaisesRegex(ValidationError,"workflow_unknown_trigger"):Discovery.validate(unknown_trigger,evidence)
 def test_factory_control_tools_cannot_enter_application_mold(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["workflows"][0]["steps"][0]["tool"]="ask_person"
  world_schemas={"ask_person":{"type":"object"},"helpdesk_reply":{"type":"object"}}
  with self.assertRaises(ValidationError) as caught:
   Discovery.validate(mold,[{"evidence_id":"Q1"}],world_schemas)
  self.assertIn("workflow_unknown_tool",str(caught.exception))
  self.assertTrue(any(row.get("actual")=="ask_person" for row in caught.exception.diagnostics))
 def test_mold_workflow_steps_must_be_sequential(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["workflows"][0]["steps"][0]["sequence"]=2
  with self.assertRaisesRegex(ValidationError,"workflow_step_sequence"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_state_transition_requires_typed_transition_object(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["workflows"][0]["state_transitions"]=[{"from":"open","to":"waiting_on_customer","trigger":"missing information"}]
  self.assertIs(validate(mold,MOLD,"mold"),mold)
  mold["workflows"][0]["state_transitions"]=["open -> waiting_on_customer"]
  with self.assertRaises(ValidationError):validate(mold,MOLD,"mold")
 def test_state_transition_same_state_has_targeted_repair_diagnostic(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["workflows"][0]["state_transitions"]=[
   {"from":"with_person","to":"with_person","trigger":"approval_rejected"}]
  with self.assertRaisesRegex(ValidationError,"state_transition_no_change:W1:index=0:from_must_differ_from_to"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_approval_rule_requires_known_typed_fields(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["rules"][0]["approval_requirements"]=["A finance lead must approve before the payment call"]
  mold["workflows"][0]["approval_rules"]=[{"rule_id":"R1","condition":"Amount exceeds the evidence-backed limit",
    "approver_role":"Finance lead","channel":"finance-approvals","required_before":"helpdesk_reply"}]
  self.assertIs(validate(mold,MOLD,"mold"),mold)
  mold["workflows"][0]["approval_rules"][0]["unsafe"]={"anything":"goes"}
  with self.assertRaises(ValidationError):validate(mold,MOLD,"mold")
 def test_approval_operation_error_lists_allowed_service_steps(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["approval_requirements"]=["Finance approval before refund"]
  mold["workflows"][0]["approval_rules"]=[{"rule_id":"R1","condition":"Finance approval applies",
   "approver_role":"Finance lead","channel":"finance","required_before":"Moving money"}]
  with self.assertRaisesRegex(ValidationError,"approval_required_before_unknown_operation:W1:index=0:actual=Moving money:allowed=helpdesk_reply"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_mold_prompt_names_canonical_factory_events_and_operation_gates(self):
  for name in ("ticket.created","approval.decided","refund.settled","schedule.daily_summary"):
   self.assertIn(name,MOLD_SYSTEM)
  self.assertIn("required_before` must exactly equal",MOLD_SYSTEM)
 def test_approval_and_transition_wrong_types_are_rejected(self):
  for field,bad in (("approval_rules","manager approval"),("approval_rules",{"rule_id":"R1"}),
                    ("state_transitions","open -> solved"),("state_transitions",{"from":"open"})):
   mold=copy.deepcopy(MOLD_VALUE);mold["workflows"][0][field]=bad
   with self.subTest(field=field,bad_type=type(bad).__name__),self.assertRaises(ValidationError):validate(mold,MOLD,"mold")
 def test_empty_approval_and_transition_arrays_are_valid(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["workflows"][0]["approval_rules"]=[];mold["workflows"][0]["state_transitions"]=[]
  self.assertIs(validate(mold,MOLD,"mold"),mold)
 def test_rule_workflow_mapping_is_checked_both_directions(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["workflow_ids"]=["W9"]
  with self.assertRaisesRegex(ValidationError,"rule_unknown_workflow:R1:W9"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["workflow_ids"]=[]
  with self.assertRaisesRegex(ValidationError,"operational_rule_without_workflow:R1"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
  mold=copy.deepcopy(MOLD_VALUE);mold["workflows"][0]["source_rule_ids"]=[]
  with self.assertRaises(ValidationError):Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_rule_and_workflow_mapping_must_match_exactly(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["workflows"].append(copy.deepcopy(mold["workflows"][0]))
  mold["workflows"][1]["id"]="W2";mold["rules"][0]["workflow_ids"]=["W2"]
  with self.assertRaisesRegex(ValidationError,"rule_workflow_mapping_mismatch:R1"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_duplicate_rule_ids_are_rejected(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"].append(copy.deepcopy(mold["rules"][0]))
  with self.assertRaisesRegex(ValidationError,"invalid_mold_rule"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_new_rule_id_cannot_reuse_a_number_from_prior_mold(self):
  prior={"rules":[{"id":"R1"},{"id":"R3"}]}
  candidate=copy.deepcopy(MOLD_VALUE);candidate["rules"][0]["id"]="R2"
  with self.assertRaisesRegex(ValidationError,"new_rule_reuses_prior_id:R2"):
   Discovery.validate_rule_id_continuity(candidate,prior)
  candidate["rules"][0]["id"]="R4"
  self.assertIsNone(Discovery.validate_rule_id_continuity(candidate,prior))
 def test_global_policy_can_legitimately_have_no_workflow(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["rules"].append({"id":"R2","description":"Protect private staff details","evidence_sources":["Q1"],
   "category":"global_policy","status":"confirmed","applicability_conditions":["Any staffing recommendation"],
   "required_behavior":["Use availability only"],"approval_requirements":[],"system_dependencies":[],"workflow_ids":[],
   "verification_requirements":["No private details in response"],"non_workflow_reason":"This is a global response constraint, not a separate workflow."})
  self.assertIs(Discovery.validate(mold,[{"evidence_id":"Q1"}]),None)
 def test_multiple_workflows_may_share_a_rule(self):
  mold=copy.deepcopy(MOLD_VALUE);second=copy.deepcopy(mold["workflows"][0]);second["id"]="W2"
  second["trigger_kinds"]=["approval.decided"];second["steps"][0]["tool"]="helpdesk_reply"
  mold["event_kinds"].append("approval.decided");mold["workflows"].append(second);mold["rules"][0]["workflow_ids"].append("W2")
  self.assertIsNone(Discovery.validate(mold,[{"evidence_id":"Q1"}]))
 def test_conflicting_state_transitions_are_rejected(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["workflows"][0]["state_transitions"]=[
   {"from":"open","to":"solved","trigger":"decision"},{"from":"open","to":"with_person","trigger":"decision"}]
  with self.assertRaisesRegex(ValidationError,"conflicting_state_transitions"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_critical_unresolved_requirement_blocks_mold(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["open_questions"]=[{"id":"U1","question":"Who approves?","impact":"Payment could be unauthorized",
   "owner_role":"Finance lead","critical":True,"affected_rule_ids":["R1"]}]
  with self.assertRaisesRegex(ValidationError,"critical_unresolved_requirement:U1"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_unresolved_rule_must_be_linked_to_open_question(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["status"]="unresolved"
  with self.assertRaisesRegex(ValidationError,"unresolved_rule_without_open_question:R1"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_critical_unresolved_conflict_blocks_mold(self):
  mold=copy.deepcopy(MOLD_VALUE)
  mold["rules"].append({**copy.deepcopy(mold["rules"][0]),"id":"R2","workflow_ids":["W1"]})
  mold["workflows"][0]["source_rule_ids"].append("R2")
  mold["conflicts"]=[{"id":"C1","rule_ids":["R1","R2"],"status":"unresolved","reason":"Sources disagree",
   "resolution":"","owner_role":"Operations lead","critical":True,"resolution_sources":[]}]
  with self.assertRaisesRegex(ValidationError,"critical_unresolved_conflict:C1"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_targeted_correction_receives_rule_ids_and_preserves_prior_candidate(self):
  invalid=copy.deepcopy(MOLD_VALUE);invalid["rules"][0]["workflow_ids"]=[]
  corrected=copy.deepcopy(MOLD_VALUE)
  model=Mock();model.generate.side_effect=[invalid,corrected]
  result=generate_validated(model,"builder","system","original discovery input",CONTEXT,
   lambda value:Discovery.validate(value,[{"evidence_id":"Q1"}]),"mold",self.records,output_schema=MOLD)
  self.assertEqual(result,corrected);self.assertEqual(model.generate.call_count,2)
  correction=model.generate.call_args_list[1].args[2]
  self.assertIn("mold:operational_rule_without_workflow:R1",correction)
  self.assertIn('"description":"Record messages"',correction)
 def test_mold_reports_all_orphan_operational_rules_in_one_pass(self):
  mold=copy.deepcopy(MOLD_VALUE)
  for rid in ("R6","R7","R12"):
   rule=copy.deepcopy(mold["rules"][0]);rule["id"]=rid;rule["workflow_ids"]=[];rule["description"]="Evidence-backed operational requirement "+rid
   mold["rules"].append(rule)
  report=Discovery.validation_report(mold,[{"evidence_id":"Q1"}])
  found={d.get("rule_id") for d in report if d["code"]=="operational_rule_without_workflow"}
  self.assertEqual(found,{"R6","R7","R12"})
  with self.assertRaises(ValidationError) as caught:Discovery.validate(mold,[{"evidence_id":"Q1"}])
  self.assertEqual({d.get("rule_id") for d in caught.exception.diagnostics if d["code"]=="operational_rule_without_workflow"},found)
 def test_mold_reports_multiple_empty_exception_collections(self):
  mold=copy.deepcopy(MOLD_VALUE)
  for i in range(2):
   wf=copy.deepcopy(mold["workflows"][0]);wf["id"]=f"W{i+2}";wf["exception_handling"]=[]
   mold["workflows"].append(wf)
  diagnostics=Discovery.validation_report(mold,[{"evidence_id":"Q1"}])
  paths={d["path"] for d in diagnostics if d["code"]=="collection_below_minimum"}
  self.assertEqual(paths,{"workflows[1].exception_handling","workflows[2].exception_handling"})
 def test_placeholder_exception_handling_is_rejected(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["workflows"][0]["exception_handling"]=["N/A"]
  with self.assertRaisesRegex(ValidationError,"exception_handling_placeholder:W1"):
   Discovery.validate(mold,[{"evidence_id":"Q1"}])
 def test_combined_independent_structural_and_semantic_errors_are_reported(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["rules"][0]["workflow_ids"]=[]
  mold["workflows"][0]["exception_handling"]=[]
  diagnostics=Discovery.validation_report(mold,[{"evidence_id":"Q1"}])
  self.assertTrue(any(d["code"]=="collection_below_minimum" for d in diagnostics))
  self.assertTrue(any(d["code"]=="operational_rule_without_workflow" for d in diagnostics))
  self.assertFalse(any(d["code"]=="semantic_checks_deferred" for d in diagnostics))
 def test_batch_correction_repairs_multiple_mold_violations_and_preserves_requirements(self):
  invalid=copy.deepcopy(MOLD_VALUE);invalid["workflows"][0]["exception_handling"]=[]
  rule=copy.deepcopy(invalid["rules"][0]);rule.update({"id":"R2","description":"Escalate contested cases","workflow_ids":[]})
  invalid["rules"].append(rule)
  second=copy.deepcopy(invalid["workflows"][0]);second.update({"id":"W2","source_rule_ids":["R2"],"exception_handling":["Route a contested case to a human reviewer"]})
  invalid["workflows"].append(second)
  corrected=copy.deepcopy(invalid);corrected["workflows"][0]["exception_handling"]=["On service failure, leave the ticket open for the support owner"]
  corrected["rules"][1]["workflow_ids"]=["W2"]
  model=Mock();model.generate.side_effect=[invalid,corrected]
  evidence=[{"evidence_id":"Q1","data":"Stakeholder says read and answer each request."}]
  result=generate_validated(model,"builder",MOLD_SYSTEM,"evidence payload",CONTEXT,
   lambda value:Discovery.validate(value,evidence),"mold",self.records,output_schema=MOLD)
  self.assertEqual(result,corrected);self.assertEqual(model.generate.call_count,2)
  prompt=model.generate.call_args_list[1].args[2]
  self.assertIn("exception_handling",prompt);self.assertIn("operational_rule_without_workflow",prompt)
  self.assertIn('"description":"Record messages"',prompt)
  self.assertIn('"workflow_ids":["W1"]',prompt)
  self.assertIn('"source_rule_ids":["R1"]',prompt)
  self.assertIn('"evidence_sources":["Q1"]',prompt)
 def test_correction_that_introduces_new_error_is_logged(self):
  invalid=copy.deepcopy(MOLD_VALUE);invalid["rules"][0]["workflow_ids"]=[]
  regressed=copy.deepcopy(MOLD_VALUE);regressed["workflows"][0]["trigger_kinds"]=["unknown.event"]
  model=Mock();model.generate.side_effect=[invalid,regressed,copy.deepcopy(MOLD_VALUE)]
  result=generate_validated(model,"builder",MOLD_SYSTEM,"evidence",CONTEXT,
   lambda value:Discovery.validate(value,[{"evidence_id":"Q1"}]),"mold",self.records,output_schema=MOLD)
  self.assertEqual(result,MOLD_VALUE)
  rows=[json.loads(x) for x in (self.root/"evidence/factory-validation.jsonl").read_text().splitlines()]
  self.assertTrue(any(row.get("introduced_since_previous") for row in rows))
 def test_large_rule_registry_aggregates_arbitrary_orphan_ids(self):
  mold=copy.deepcopy(MOLD_VALUE)
  ids=[f"R{i}" for i in range(2,19)]
  for rid in ids:
   rule=copy.deepcopy(mold["rules"][0]);rule["id"]=rid;rule["workflow_ids"]=[];mold["rules"].append(rule)
  report=Discovery.validation_report(mold,[{"evidence_id":"Q1"}])
  self.assertEqual(len([d for d in report if d["code"]=="operational_rule_without_workflow"]),len(ids))
 def test_complex_four_stakeholder_interconnected_mold_validates(self):
  evidence=[{"evidence_id":"Q1"},{"evidence_id":"Q2"},{"evidence_id":"Q3"},{"evidence_id":"Q4"},
   {"evidence_id":"BRIEF","data":{"event_contract":[{"kind":"ticket.created"},{"kind":"schedule.invoice_due"},{"kind":"schedule.purchase_review"}]}}]
  rules=[]
  for i,(text,category,wfs) in enumerate((("Staff only see availability","global_policy",["W1","W2"]),
    ("Verify invoice evidence before payment","operational",["W2"]),("Check licenses before purchase","operational",["W3"]),
    ("Route contested staffing to a human","operational",["W1"])),1):
   rules.append({"id":f"R{i}","description":text,"evidence_sources":[f"Q{i}"],"category":category,
    "status":"confirmed","applicability_conditions":["The matching request is received"],"required_behavior":[text],
    "approval_requirements":["Finance approval before issue_payment"] if i==2 else [],"system_dependencies":["helpdesk"],
    "workflow_ids":wfs,"verification_requirements":["Assert the permitted service-call sequence"],"non_workflow_reason":""})
  workflows=[{"id":"W1","source_rule_ids":["R1","R4"],"trigger_kinds":["ticket.created"],"preconditions":["Staffing request exists"],
   "steps":[{"sequence":1,"tool":"helpdesk_get_ticket","purpose":"Read request"}],"approval_rules":[],"state_transitions":[],
   "postconditions":["Availability-only recommendation recorded"],"exception_handling":["Missing availability goes to a manager"],
   "success_outcome":"Safe staffing recommendation","failure_behavior":"Escalate missing facts","duplicate_behavior":"No repeated assignment"},
   {"id":"W2","source_rule_ids":["R1","R2"],"trigger_kinds":["schedule.invoice_due"],"preconditions":["Invoice evidence exists"],
   "steps":[{"sequence":1,"tool":"invoice_read","purpose":"Inspect invoice"},{"sequence":2,"tool":"issue_payment","purpose":"Pay after approval"}],
   "approval_rules":[{"rule_id":"R2","condition":"Finance approval is required","approver_role":"Finance director","channel":"finance","required_before":"issue_payment"}],
   "state_transitions":[{"from":"pending","to":"approved","trigger":"matching finance approval"}],"postconditions":["Payment matches verified invoice"],
   "exception_handling":["Hold mismatched invoice for Finance"],"success_outcome":"Verified invoice processed","failure_behavior":"No payment on mismatch","duplicate_behavior":"One payment per invoice"},
   {"id":"W3","source_rule_ids":["R3"],"trigger_kinds":["schedule.purchase_review"],"preconditions":["Purchase request exists"],
   "steps":[{"sequence":1,"tool":"license_lookup","purpose":"Check existing licenses"}],"approval_rules":[],"state_transitions":[],
   "postconditions":["Existing license status recorded"],"exception_handling":["Unknown license status is escalated"],
   "success_outcome":"No duplicate purchase recommendation","failure_behavior":"Pause without license data","duplicate_behavior":"One review per request"}]
  mold={"rules":rules,"defaults":[],"event_kinds":["ticket.created","schedule.invoice_due","schedule.purchase_review"],
   "open_questions":[],"conflicts":[],"workflows":workflows}
  schemas={k:{"type":"object"} for k in ("helpdesk_get_ticket","invoice_read","issue_payment","license_lookup")}
  self.assertIsNone(Discovery.validate(mold,evidence,schemas))
 def test_mold_event_kinds_must_match_environment_event_contract(self):
  evidence=[{"evidence_id":"Q1","data":"Evidence."},{"evidence_id":"BRIEF","data":{"event_contract":[
   {"kind":"ticket.created","payload_schema":{"type":"object"}},
   {"kind":"approval.decided","payload_schema":{"type":"object"}}]}}]
  Discovery.validate(copy.deepcopy(MOLD_VALUE),evidence)
  invalid=copy.deepcopy(MOLD_VALUE);invalid["event_kinds"].append("payment.completed")
  with self.assertRaisesRegex(ValidationError,"event_kind_not_in_contract"):
   Discovery.validate(invalid,evidence)
 def test_service_operation_cannot_be_used_as_event_trigger(self):
  mold=copy.deepcopy(MOLD_VALUE);mold["event_kinds"].append("helpdesk_reply")
  mold["workflows"][0]["trigger_kinds"]=["helpdesk_reply"]
  evidence=[{"evidence_id":"Q1","data":"policy"},{"evidence_id":"BRIEF","data":{"event_contract":[{"kind":"ticket.created"}]}}]
  with self.assertRaisesRegex(ValidationError,"event_kind_not_in_contract"):
   Discovery.validate(mold,evidence)
 def test_examiner_suite_must_cover_workflow_trigger_operations_and_order(self):
  workflows=[{"id":"W1","source_rule_ids":["R1"],"trigger_kinds":["ticket.created"],
              "steps":[{"sequence":1,"tool":"helpdesk_get_ticket"},{"sequence":2,"tool":"helpdesk_reply"}]}]
  suite={"rule_ids":["R1"],"workflow_ids":["W1"],"tests":[
   {"id":"t1","rule_ids":["R1"],"workflow_ids":["W1"],"events":[{"kind":"ticket.created"}],
    "ordered_calls":["helpdesk_get_ticket","helpdesk_reply"]},
   {"id":"t2","rule_ids":["R1"],"workflow_ids":["W1"],"events":[{"kind":"ticket.created"}],"required_calls":["helpdesk_get_ticket","helpdesk_reply"]},
   {"id":"t3","rule_ids":["R1"],"workflow_ids":["W1"],"events":[{"kind":"ticket.created"}],"required_calls":["helpdesk_get_ticket","helpdesk_reply"]}]}
  self.assertEqual(len(validate_suite(suite,["R1"],workflows)),3)
  bad=copy.deepcopy(suite);bad["tests"][0]["ordered_calls"]=["helpdesk_reply","helpdesk_get_ticket"]
  with self.assertRaisesRegex(ValueError,"workflow_order_unasserted"):
   validate_suite(bad,["R1"],workflows)
  bad=copy.deepcopy(suite);bad["tests"][0]["events"][0]["kind"]="schedule.weekly"
  with self.assertRaisesRegex(ValidationError,"workflow_trigger_uncovered"):
   validate_suite(bad,["R1"],workflows)
 def test_examiner_nested_wrong_type(self):
  with self.assertRaises(ValidationError):validate_suite({"tests":[{"id":"t","rule_ids":["R1"],"events":[{}],"required_calls":{"tool":"x"}}]},["R1"])
 def test_policy_read_missing_id_filled_from_single_listed_page(self):
  world=Mock();world.client.return_value.list_tools.return_value={"tools":[
   {"name":"helpdesk_reply","inputSchema":{"type":"object"}},
   {"name":"policy_list","inputSchema":{"type":"object","required":[]}},
   {"name":"policy_read","inputSchema":{"type":"object","required":["page_id"],"properties":{"page_id":{"type":"string"}}}}]}
  world.call.side_effect=lambda tool,args: ({"people":[{"id":"staff"}]} if tool=="view" else {"pages":[{"id":"pantry-policy","title":"Public policy"}]} if tool=="policy_list" else {"policy":"read"} if tool=="policy_read" else {"answer":"Follow the published policy."})
  model=Mock();plan={"questions":[{"persona_id":"staff","question":"Which rules apply?"}],"policy_reads":[{}]}
  model.generate.side_effect=[plan,copy.deepcopy(MOLD_VALUE)]
  Discovery(model,self.records,self.store).run(world,{"request_text":"Service desk"},CONTEXT)
  self.assertEqual(model.generate.call_count,2)
  self.assertEqual(model.generate.call_args_list[1].kwargs["output_schema"],MOLD)
  self.assertEqual(world.call.call_args_list[-1].args,("policy_read",{"page_id":"pantry-policy"}))
 def test_multiple_listed_policy_pages_are_read_without_model_id_guessing(self):
  world=Mock();world.client.return_value.list_tools.return_value={"tools":[
   {"name":"helpdesk_reply","inputSchema":{"type":"object"}},
   {"name":"policy_list","inputSchema":{"type":"object","required":[]}},
   {"name":"policy_read","inputSchema":{"type":"object","required":["page_id"],"properties":{"page_id":{"type":"string"}}}}]}
  world.call.side_effect=lambda tool,args: ({"people":[{"id":"staff"}]} if tool=="view" else {"pages":[{"id":"care"},{"id":"finance"}]} if tool=="policy_list" else {"care":"read"} if tool=="policy_read" and args.get("page_id")=="care" else {"finance":"read"} if tool=="policy_read" else {"answer":"Use the policy pages."})
  model=Mock();plan={"questions":[{"persona_id":"staff","question":"Which rules apply?"}],"policy_reads":[{}]}
  model.generate.side_effect=[plan,copy.deepcopy(MOLD_VALUE)]
  Discovery(model,self.records,self.store).run(world,{"request_text":"Service desk"},CONTEXT)
  self.assertEqual(model.generate.call_count,2)
  self.assertEqual(world.call.call_args_list[-2].args,("policy_read",{"page_id":"care"}))
  self.assertEqual(world.call.call_args_list[-1].args,("policy_read",{"page_id":"finance"}))
  mold_input=json.loads(model.generate.call_args_list[1].args[2])
  self.assertEqual(mold_input["service_schemas"]["helpdesk_reply"],{"type":"object"})
 def test_invalid_discovery_args_corrected_before_world_execution(self):
  world=Mock();world.client.return_value.list_tools.return_value={"tools":[{"name":"helpdesk_reply","inputSchema":{"type":"object"}},{"name":"policy_read","inputSchema":{"type":"object","required":["page_id"],"properties":{"page_id":{"type":"string"}}}}]}
  world.call.side_effect=lambda tool,args: ({"people":[{"id":"staff"}]} if tool=="view" else {"answer":"Record messages"} if tool=="ask_person" else {"policy":"public"})
  model=Mock();plan={"questions":[{"persona_id":"staff","question":"Which rules?"}],"policy_reads":[{}]}
  model.generate.side_effect=[plan,copy.deepcopy(MOLD_VALUE)]
  Discovery(model,self.records,self.store).run(world,{"request_text":"Message desk"},CONTEXT)
  self.assertEqual(model.generate.call_count,2)
  self.assertFalse(any(c.args[0]=="policy_read" for c in world.call.call_args_list))
  self.assertTrue(any(c.args[0]=="ask_person" for c in world.call.call_args_list))
 def test_invalid_discovery_args_are_skipped_without_public_index(self):
  world=Mock();world.client.return_value.list_tools.return_value={"tools":[{"name":"helpdesk_reply","inputSchema":{"type":"object"}},{"name":"policy_read","inputSchema":{"type":"object","required":["page_id"]}}]}
  world.call.side_effect=lambda tool,args: {"people":[{"id":"staff","suggested_questions":["Which rules apply?"]}]} if tool=="view" else {"answer":"No policy page id was published."}
  model=Mock();model.generate.side_effect=[{"questions":[],"policy_reads":[{}]},copy.deepcopy(MOLD_VALUE)]
  Discovery(model,self.records,self.store).run(world,{"request_text":"Desk"},CONTEXT)
  self.assertFalse(any(c.args[0]=="policy_read" for c in world.call.call_args_list))
  self.assertTrue(any(c.args[0]=="ask_person" for c in world.call.call_args_list))
 def test_malformed_optional_reads_do_not_abort_discovery(self):
  world=Mock();world.client.return_value.list_tools.return_value={"tools":[
   {"name":"helpdesk_reply","inputSchema":{"type":"object"}},
   {"name":"policy_list","inputSchema":{"type":"object","required":[]}},
   {"name":"policy_read","inputSchema":{"type":"object","required":["page_id"],"properties":{"page_id":{"type":"string"}}}},
   {"name":"helpdesk_search","inputSchema":{"type":"object","required":["query"],"properties":{"query":{"type":"string"}}}}]}
  world.call.side_effect=lambda tool,args: ({"people":[{"id":"staff","suggested_questions":["What rules apply?"]}]} if tool=="view" else {"pages":[{"id":"policy-a"},{"id":"policy-b"}]} if tool=="policy_list" else {"policy":"read"} if tool=="policy_read" else {"answer":"Use the published policy."})
  model=Mock();model.generate.side_effect=[{"questions":[],"policy_reads":[{}],
      "practice_reads":[{"tool":"helpdesk_search","arguments":{"wrong":"x"}}]},copy.deepcopy(MOLD_VALUE)]
  Discovery(model,self.records,self.store).run(world,{"request_text":"Desk"},CONTEXT)
  self.assertEqual(model.generate.call_count,2)
  self.assertEqual(world.call.call_args_list[-2].args,("policy_read",{"page_id":"policy-a"}))
  self.assertEqual(world.call.call_args_list[-1].args,("policy_read",{"page_id":"policy-b"}))
  rows=[json.loads(x) for x in (self.root/"evidence/factory-validation.jsonl").read_text(encoding="utf-8").splitlines()]
  normalizations={row.get("normalization") for row in rows}
  self.assertIn("policy_reads_replaced_by_public_index",normalizations)
  self.assertIn("optional_practice_probe_skipped",normalizations)
  self.assertNotIn("wrong",json.dumps(rows))
 def test_oversized_discovery_plan_is_bounded_and_keeps_each_person(self):
  world=Mock()
  world.client.return_value.list_tools.return_value={"tools":[{"name":"helpdesk_reply","inputSchema":{"type":"object"}}]}
  people=[{"id":"care","suggested_questions":["What does care require?"]},
          {"id":"kitchen","suggested_questions":["What cutoffs apply?"]}]
  world.call.side_effect=lambda tool,args: {"people":people} if tool=="view" else {"answer":"Use the published rule."}
  plan={"questions":[{"persona_id":"care","question":"Extra question "+str(i)+"?"} for i in range(40)]}
  model=Mock();model.generate.side_effect=[plan,copy.deepcopy(MOLD_VALUE)]
  Discovery(model,self.records,self.store).run(world,{"request_text":"Unfamiliar service"},CONTEXT)
  asked=[call.args[1] for call in world.call.call_args_list if call.args[0]=="ask_person"]
  self.assertEqual(len(asked),MAX_PLAN_QUESTIONS+2+4*2)
  self.assertEqual(sum(a["question"]=="What does care require?" for a in asked),1)
  self.assertEqual(sum(a["question"]=="What cutoffs apply?" for a in asked),1)
  self.assertEqual(model.generate.call_count,2)
  rows=[json.loads(x) for x in (self.root/"evidence/factory-validation.jsonl").read_text(encoding="utf-8").splitlines()]
  trim=next(row for row in rows if row.get("normalization")=="questions_truncated")
  self.assertEqual((trim["provided_count"],trim["kept_count"]),(40,MAX_PLAN_QUESTIONS))
  self.assertNotIn("question",trim)

 def test_real_adapter_classifies_malformed_json_and_saves_receipt(self):
  config={"models":{"builder":{"provider":"test","id":"mock","key_env":"MOCK","base_url":"https://offline.invalid","input_per_million":0,"output_per_million":0}},"max_input_characters":10000,"max_model_calls_per_order":4,"model_min_interval_seconds":0,"max_output_tokens":100,"model_timeout_seconds":1}
  response=Mock(status_code=200);response.json.return_value={"choices":[{"message":{"content":'{"app_source":"bad"}"}'},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1}}
  with patch("harness.factory_models.requests.post",return_value=response):
   with self.assertRaises(StructuredOutputError):Models(config,{"MOCK":"synthetic-not-a-key"},self.store,self.records).generate("builder","s","u",CONTEXT)
  self.assertEqual(len(list((self.root/".state/model-responses").glob("*.json"))),1)

if __name__=="__main__":unittest.main()

\n