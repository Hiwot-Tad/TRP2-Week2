"""Offline tests for the independent examiner suite and bounded field repair."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from harness.factory_gate import validate_suite
from harness.factory_pipeline import (Pipeline, generate_examiner_suite, _complete_mold_workflow_assertions,
    _examiner_patch_schema, _examiner_coverage_plan, _coverage_obligations,
    _merge_focused_cases,
    _focused_case_schema, _missing_case_fixture_tools, EXAMINER_COVERAGE_REPAIR_SYSTEM)
from harness.factory_records import Records
from harness.factory_validation import SUITE, ValidationError, validate
from harness.factory_models import ModelError,ModelTimeoutError,StructuredOutputError
from harness.store import Store

RULES=[{"id":"R1","description":"Reply to an identified ticket.","required_behavior":["Read then reply"],"approval_requirements":[]}]
WORKFLOWS=[{"id":"W1","source_rule_ids":["R1"],"trigger_kinds":["ticket.created"],
 "steps":[{"sequence":1,"tool":"helpdesk_reply","purpose":"Reply"}],"success_outcome":"A reply is recorded.","failure_behavior":"Keep the ticket open."}]
REPLY_OUTPUT={"type":"object","required":["ok"],"properties":{"ok":{"type":"boolean"}}}
MOLD={"version":"1.0.0","rules":RULES,"workflows":WORKFLOWS,
      "service_contracts":[{"name":"helpdesk_reply","outputSchema":REPLY_OUTPUT}]}
SCHEMAS={"helpdesk_reply":{"type":"object","required":["ticket_id","text"],
 "properties":{"ticket_id":{"type":"string"},"text":{"type":"string"}}}}
CONTEXT={"run_id":"examiner-offline","order_id":"new","product_id":"product","version":"1.0.0"}

def suite_value(bad_status=False):
    tests=[]
    for n in range(1,4):
        tests.append({"id":f"T{n}","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":f"T{n}"}}],
            "required_calls":["helpdesk_reply"],"forbidden_tools":[],
            "expected_statuses":["pending" if bad_status and n==1 else "handled"],
            "repeat":1,"money_moving":False})
    return {"rule_ids":["R1"],"workflow_ids":["W1"],"tests":tests}

def fixtures_for(tools,ticket_id="T4"):
    return [{"tool":tool,"arguments":{"ticket_id":ticket_id,**({"text":"A reply"} if tool=="helpdesk_reply" else {})},
        "response":{"ok":True}} for tool in tools]

def validator(value):
    validate_suite(value,{"R1"},WORKFLOWS,SCHEMAS)

def missing_response_suite():
    value=suite_value();value["tests"][0]["fixtures"]=[{"tool":"helpdesk_reply","arguments":{"ticket_id":"T1","text":"Reply"}}]
    return value

def response_patch(response):
    fixtures=missing_response_suite()["tests"][0]["fixtures"]
    fixtures[0]["response"]=response
    return {"updates":[{"test_id":"T1","fields":{"fixtures":fixtures}}]}

class ExaminerGenerationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.records=Records(Path(self.temp.name))
        self.data={"mold":MOLD,"service_schemas":SCHEMAS,"sdk":"SDK text is deliberately omitted from correction."}

    def test_correction_patch_schema_is_field_scoped_per_test_id(self):
        schema=_examiner_patch_schema({"T1":{"ordered_calls"},"T2":{"workflow_ids"}})
        valid={"updates":[{"test_id":"T1","fields":{"ordered_calls":["helpdesk_reply"]}},
                         {"test_id":"T2","fields":{"workflow_ids":["W1"]}}]}
        validate(valid,schema,"test_patch")
        invalid={"updates":[{"test_id":"T1","fields":{"workflow_ids":["W1"]}}]}
        with self.assertRaises(ValidationError):validate(invalid,schema,"test_patch")

    def test_valid_schema_constrained_suite_is_accepted_in_one_call(self):
        models=Mock();expected=suite_value();models.generate.return_value=expected
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result,expected)
        self.assertEqual(models.generate.call_count,1)
        self.assertIs(models.generate.call_args.kwargs["output_schema"],SUITE)
        self.assertEqual(models.generate.call_args.kwargs["max_output_tokens"],6000)

    def test_initial_examiner_prompt_receives_deterministic_rule_workflow_coverage_plan(self):
        data=copy.deepcopy(self.data)
        rule2=copy.deepcopy(RULES[0]);rule2.update({"id":"R2","workflow_ids":["W2"]})
        workflow2={"id":"W2","source_rule_ids":["R2"],"trigger_kinds":["schedule.daily_summary"],
            "steps":[{"sequence":1,"tool":"helpdesk_reply","purpose":"Record summary"}]}
        data["mold"]["rules"][0]["workflow_ids"]=["W1"]
        data["mold"]["rules"].append(rule2);data["mold"]["workflows"].append(workflow2)
        models=Mock();models.generate.return_value=suite_value()
        generate_examiner_suite(models,data,CONTEXT,self.records,lambda _suite:None)
        prompt=json.loads(models.generate.call_args.args[2])
        self.assertEqual(prompt["coverage_plan"]["workflows"][1],{
            "id":"W2","rule_ids":["R2"],"trigger_kinds":["schedule.daily_summary"],
            "ordered_operations":["helpdesk_reply"],"covered_by_test_ids":[]})
        self.assertEqual(prompt["coverage_plan"]["rules"][1]["covered_by_test_ids"],[])
        self.assertIn("coverage_plan",models.generate.call_args.args[1])

    def test_truncated_examiner_generation_gets_one_compact_retry(self):
        models=Mock();expected=suite_value()
        models.generate.side_effect=[StructuredOutputError("response:truncated_output"),expected]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result,expected)
        self.assertEqual(models.generate.call_count,2)
        self.assertIn("category: truncated_output",models.generate.call_args.args[2])
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertTrue(any(row.get("outcome")=="generation_recovered" for row in rows))

    def test_money_moving_examiner_cases_are_replayed_before_gate(self):
        models=Mock();expected=suite_value()
        expected["tests"][0]["money_moving"]=True
        models.generate.return_value=expected
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["repeat"],2)
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        row=next(x for x in rows if x.get("normalization")=="money_moving_repeat_minimum")
        self.assertEqual(row["test_ids"],["T1"])

    def test_unsupported_control_plane_tool_gets_targeted_semantic_repair(self):
        candidate=suite_value();candidate["tests"][0]["required_calls"]=["ask_person","helpdesk_reply"]
        def invalid_tool_validator(value):
            validate_suite(value,{"R1"},WORKFLOWS,SCHEMAS)
            for test in value["tests"]:
                if any((call if isinstance(call,str) else call.get("tool"))=="ask_person" for call in test.get("required_calls",[])):
                    raise ValidationError("examiner_unknown_operation:"+test["id"]+":ask_person")
        patch={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,patch]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,invalid_tool_validator)
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])
        self.assertEqual(models.generate.call_count,2)

    def test_unknown_operation_patch_must_fix_named_field_and_drop_invalid_fixture(self):
        candidate=suite_value();candidate["tests"][0]["required_calls"]=["ask_person","helpdesk_reply"]
        candidate["tests"][0]["fixtures"]=[{"tool":"ask_person","arguments":{},"response":{"answer":"not app-callable"}}]
        incomplete={"updates":[{"test_id":"T1","fields":{"fixtures":[]}}]}
        corrected={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"],"fixtures":[]}}]}
        models=Mock();models.generate.side_effect=[candidate,incomplete,corrected]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])
        self.assertEqual(result["tests"][0]["fixtures"],[])
        second=json.loads(models.generate.call_args_list[2].args[2])
        self.assertIn("unsupported_operation_remains",second["previous_patch_errors"][0])

    def test_unasserted_examiner_case_gets_targeted_observable_assertion_repair(self):
        candidate=suite_value();candidate["tests"][0].pop("required_calls")
        patch={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,patch]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])
        self.assertEqual(models.generate.call_count,2)

    def test_unasserted_case_with_one_rule_trigger_workflow_is_completed_deterministically(self):
        candidate=suite_value()
        test=candidate["tests"][0]
        test.pop("workflow_ids")
        test.pop("required_calls")
        test["forbidden_tools"]=[]
        patch={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,patch]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(models.generate.call_count,2)
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])

    def test_asserted_case_without_workflow_link_is_linked_only_to_unique_match(self):
        data=copy.deepcopy(self.data)
        candidate=suite_value()
        for test in candidate["tests"]:test.pop("workflow_ids")
        models=Mock();models.generate.return_value=candidate
        result=generate_examiner_suite(models,data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["workflow_ids"],["W1"])
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])
        self.assertEqual(models.generate.call_count,1)
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        repair=next(row for row in rows if row.get("outcome")=="deterministic_unambiguous_case_assertions")
        self.assertEqual(repair["changed_cases"][0]["test_id"],"T1")
        self.assertEqual(repair["changed_cases"][0]["assertion_count"],1)

    def test_correction_request_and_patch_are_preserved_with_assertion_counts(self):
        candidate=suite_value();candidate["tests"][0].pop("required_calls")
        patch={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,patch]
        generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        private=Path(self.temp.name)/".state/examiner-generation/product/new"
        request=json.loads((private/"correction-01-request.json").read_text())
        saved_patch=json.loads((private/"correction-01-patch.json").read_text())
        self.assertIn("case_has_no_observable_assertions:T1",request["semantic_validation_error"])
        self.assertEqual(saved_patch,patch)
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        applied=next(row for row in rows if row.get("outcome")=="targeted_patch_applied")
        self.assertEqual(applied["assertion_counts_before"]["T1"],0)
        self.assertGreater(applied["assertion_counts_after"]["T1"],0)

    def test_multiple_cases_without_assertions_are_reported_together(self):
        candidate=suite_value()
        candidate["tests"][0].pop("required_calls");candidate["tests"][1].pop("required_calls")
        with self.assertRaises(ValidationError) as caught:
            validator(candidate)
        diagnostics=caught.exception.diagnostics
        self.assertEqual({item["test_id"] for item in diagnostics if item["code"]=="case_has_no_observable_assertions"},{"T1","T2"})
        self.assertIn("case_has_no_observable_assertions:T1",str(caught.exception))
        self.assertIn("case_has_no_observable_assertions:T2",str(caught.exception))

    def test_empty_event_assertion_and_missing_observable_case_are_both_reported(self):
        candidate=suite_value();candidate["tests"][0].pop("required_calls")
        candidate["tests"][0]["event_assertions"]=[{"event_index":0}]
        with self.assertRaises(ValidationError) as caught:validator(candidate)
        codes={item["code"] for item in caught.exception.diagnostics}
        self.assertIn("empty_event_assertion",codes)
        self.assertIn("case_has_no_observable_assertions",codes)

    def test_unsupported_assertion_fields_and_invalid_references_are_reported(self):
        candidate=suite_value()
        candidate["tests"][0]["event_assertions"]=[{"event_index":0,"assertion_type":"eventually"}]
        candidate["tests"][1]["required_calls"]=[{"tool":"helpdesk_reply","arguments":{"ticket_id":7}}]
        with self.assertRaises(ValidationError) as caught:validator(candidate)
        diagnostics=caught.exception.diagnostics
        self.assertTrue(any(item["code"]=="unsupported_assertion_fields" and item["test_id"]=="T1" for item in diagnostics))
        self.assertTrue(any(item["code"]=="empty_event_assertion" and item["test_id"]=="T1" for item in diagnostics))
        self.assertTrue(any(item["code"]=="invalid_assertion_arguments" and item["test_id"]=="T2" for item in diagnostics))

    def test_required_and_forbidden_same_operation_is_contradictory(self):
        candidate=suite_value();candidate["tests"][0]["forbidden_tools"]=["helpdesk_reply"]
        with self.assertRaises(ValidationError) as caught:validator(candidate)
        self.assertTrue(any(item["code"]=="contradictory_assertions" for item in caught.exception.diagnostics))

    def test_unasserted_workflow_action_generates_a_focused_case(self):
        candidate=suite_value()
        for test in candidate["tests"]:
            test.pop("required_calls",None);test["state_assertions"]=[{"key":"ticket:"+test["id"],"expected":{"seen":True}}]
        focused={"tests":[{"id":"T4","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T4"}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"]),
            "expected_statuses":["handled"]}]}
        models=Mock();models.generate.side_effect=[candidate,focused]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(len(result["tests"]),4)
        self.assertEqual(result["tests"][-1]["required_calls"],["helpdesk_reply"])
        self.assertEqual(models.generate.call_count,2)

    def test_workflow_action_and_order_gaps_generate_one_focused_case(self):
        data=copy.deepcopy(self.data)
        data["mold"]["workflows"][0]["steps"]=[
            {"sequence":1,"tool":"helpdesk_get_ticket","purpose":"Read the ticket"},
            {"sequence":2,"tool":"helpdesk_reply","purpose":"Reply to the customer"}]
        schemas={**SCHEMAS,"helpdesk_get_ticket":{"type":"object","properties":{"ticket_id":{"type":"string"}}}}
        data["service_schemas"]=schemas
        candidate=suite_value()
        for test in candidate["tests"]:test["required_calls"]=["helpdesk_get_ticket"]
        obligations=_coverage_obligations(candidate,data["mold"])
        self.assertEqual(obligations[0]["kind"],"order")
        focused={"tests":[{"id":"T4","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T4"}}],
            "required_calls":["helpdesk_get_ticket","helpdesk_reply"],
            "ordered_calls":["helpdesk_get_ticket","helpdesk_reply"],
            "fixtures":fixtures_for(["helpdesk_get_ticket","helpdesk_reply"]),"expected_statuses":["handled"]}]}
        models=Mock();models.generate.side_effect=[candidate,focused]
        def complete(value):validate_suite(value,{"R1"},data["mold"]["workflows"],schemas)
        result=generate_examiner_suite(models,data,CONTEXT,self.records,complete)
        self.assertEqual(models.generate.call_count,2)
        self.assertEqual(result["tests"][-1]["required_calls"],["helpdesk_get_ticket","helpdesk_reply"])
        self.assertEqual(result["tests"][-1]["ordered_calls"],["helpdesk_get_ticket","helpdesk_reply"])
        prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertTrue(prompt["requirements"]["exact_operation_obligation_must_appear_in_required_calls_or_ordered_calls"])
        self.assertTrue(any(row.get("operation")=="helpdesk_reply" and row.get("workflow_step",{}).get("purpose")=="Reply to the customer"
                            for row in prompt["exact_observation_targets"]))
        self.assertEqual(set(prompt["service_schemas"]),{"helpdesk_get_ticket","helpdesk_reply"})
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertTrue(any(row.get("outcome")=="focused_coverage_cases_merged" for row in rows))

    def test_empty_event_cleanup_and_workflow_completion_do_not_crash(self):
        candidate=suite_value()
        candidate["tests"][0]["event_assertions"]=[{"event_index":0}]
        diagnostics=[{"code":"workflow_actions_unasserted","workflow_id":"W1"}]
        changed=_complete_mold_workflow_assertions(candidate,WORKFLOWS,diagnostics,self.records,CONTEXT)
        self.assertTrue(changed)
        test=candidate["tests"][0]
        self.assertEqual(test["event_assertions"],[])
        self.assertEqual(test["required_calls"],["helpdesk_reply"])
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        completion=next(row for row in rows if row.get("outcome")=="deterministic_workflow_assertion_completion")
        self.assertEqual(completion["changed_workflows"],1)
        self.assertTrue(any(change.get("field")=="event_assertions" for change in completion["changes"]))

    def test_workflow_order_gap_generates_case_with_ordered_calls(self):
        data=copy.deepcopy(self.data)
        data["mold"]["workflows"][0]["steps"]=[{"sequence":1,"tool":"helpdesk_get_ticket","purpose":"Read"},
            {"sequence":2,"tool":"helpdesk_reply","purpose":"Reply"}]
        schemas={**SCHEMAS,"helpdesk_get_ticket":{"type":"object","properties":{"ticket_id":{"type":"string"}}}}
        data["service_schemas"]=schemas
        def validate_order(value):validate_suite(value,{"R1"},data["mold"]["workflows"],schemas)
        candidate=suite_value()
        for test in candidate["tests"]:test["required_calls"]=["helpdesk_get_ticket","helpdesk_reply"]
        focused={"tests":[{"id":"T4","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T4"}}],
            "required_calls":["helpdesk_get_ticket","helpdesk_reply"],
            "ordered_calls":["helpdesk_get_ticket","helpdesk_reply"],
            "fixtures":fixtures_for(["helpdesk_get_ticket","helpdesk_reply"]),"expected_statuses":["handled"]}]}
        models=Mock();models.generate.side_effect=[candidate,focused]
        result=generate_examiner_suite(models,data,CONTEXT,self.records,validate_order)
        self.assertEqual(result["tests"][-1]["ordered_calls"],["helpdesk_get_ticket","helpdesk_reply"])
        self.assertEqual(models.generate.call_count,2)

    def test_missing_rule_coverage_generates_a_new_case_and_preserves_existing(self):
        data=copy.deepcopy(self.data)
        data["mold"]["rules"].append({**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W1"]})
        data["mold"]["workflows"][0]["source_rule_ids"].append("R2")
        candidate=suite_value();candidate["rule_ids"]=["R1","R2"]
        new_case={"id":"T4","rule_ids":["R2"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"KIT-1"}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"],"KIT-1"),
            "expected_statuses":["handled"]}
        def complete(value):validate_suite(value,{"R1","R2"},data["mold"]["workflows"],SCHEMAS)
        models=Mock();models.generate.side_effect=[candidate,{"tests":[new_case]}]
        result=generate_examiner_suite(models,data,CONTEXT,self.records,complete)
        self.assertEqual(result["tests"][:3],candidate["tests"])
        self.assertIn("R2",result["tests"][3]["rule_ids"])
        prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertIn("rule:R2",{row["id"] for row in prompt["obligations"]})

    def test_control_plane_operation_repair_gets_rule_linked_workflow_context(self):
        candidate=suite_value();candidate["tests"][0].pop("workflow_ids")
        candidate["tests"][0]["required_calls"]=["ask_person"]
        patch={"updates":[{"test_id":"T1","fields":{"workflow_ids":["W1"],"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,patch]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])
        prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertEqual([row["id"] for row in prompt["rules"]],["R1"])
        self.assertEqual([row["id"] for row in prompt["workflows"]],["W1"])
        self.assertNotIn("fixtures",prompt["targets"][0]["invalid_fields"])

    def test_batch_repair_fixes_all_unasserted_tests_and_preserves_valid_case(self):
        candidate=suite_value();candidate["tests"][0].pop("required_calls");candidate["tests"][1].pop("required_calls")
        patch={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"]}},
                           {"test_id":"T2","fields":{"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,patch]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual([test["required_calls"] for test in result["tests"]],[["helpdesk_reply"],["helpdesk_reply"],["helpdesk_reply"]])
        self.assertEqual(result["tests"][2],candidate["tests"][2])
        prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertEqual({item["test_id"] for item in prompt["targets"]},{"T1","T2"})
        self.assertIn("helpdesk_reply",prompt["fixture_contract"]["service_contracts"])

    def test_semantically_ineffective_patch_retry_receives_latest_exact_error(self):
        candidate=suite_value();candidate["tests"][0].pop("required_calls")
        no_op={"updates":[{"test_id":"T1","fields":{"required_calls":[]}}]}
        fixed={"updates":[{"test_id":"T1","fields":{"required_calls":["helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,no_op,fixed]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["required_calls"],["helpdesk_reply"])
        retry=json.loads(models.generate.call_args_list[2].args[2])
        self.assertIn("case_has_no_observable_assertions:T1",retry["previous_patch_errors"][0])

    def test_unchanged_patch_stops_as_no_progress(self):
        candidate=suite_value();candidate["tests"][0]["required_calls"]=["ask_person","helpdesk_reply"]
        no_op={"updates":[{"test_id":"T1","fields":{"required_calls":["ask_person","helpdesk_reply"]}}]}
        models=Mock();models.generate.side_effect=[candidate,no_op]
        with self.assertRaisesRegex(ValidationError,"examiner_correction_no_progress"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(models.generate.call_count,2)

    def test_uncovered_rule_gets_repair_only_on_linked_workflow_case(self):
        data=copy.deepcopy(self.data)
        rule={**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W2"]}
        workflow={**copy.deepcopy(WORKFLOWS[0]),"id":"W2","source_rule_ids":["R2"]}
        data["mold"]["rules"].append(rule);data["mold"]["workflows"].append(workflow)
        candidate=suite_value();candidate["rule_ids"].append("R2");candidate["workflow_ids"].append("W2")
        for test in candidate["tests"]:
            test["fixtures"]=fixtures_for(["helpdesk_reply"],test["id"])
        def coverage_validator(value):
            if "R2" not in {rid for test in value["tests"] for rid in test["rule_ids"]}:
                raise ValidationError("examiner_contract:uncovered_rules:R2")
            validate_suite(value,{"R1","R2"},data["mold"]["workflows"],SCHEMAS)
        new_case={"id":"T4","rule_ids":["R2"],"workflow_ids":["W2"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"R2-case"}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"],"R2-case"),
            "expected_statuses":["handled"]}
        models=Mock();models.generate.side_effect=[candidate,{"tests":[new_case]}]
        result=generate_examiner_suite(models,data,CONTEXT,self.records,coverage_validator)
        self.assertIn("R2",result["tests"][-1]["rule_ids"])
        self.assertEqual(models.generate.call_count,2)

    def test_generated_fixture_missing_response_is_rejected(self):
        with self.assertRaisesRegex(ValidationError,"tests.0.fixtures.0:required missing=response"):
            validate(missing_response_suite(),SUITE,"examiner")

    def test_generation_prompt_derives_fixture_contract_and_example_from_schema(self):
        models=Mock();models.generate.return_value=suite_value()
        generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        system=models.generate.call_args.args[1]
        prompt=json.loads(models.generate.call_args.args[2])
        contract=prompt["fixture_generation_contract"]
        self.assertIn("response` (JSON object)",system)
        self.assertEqual(contract["fixture_item_schema"],SUITE["properties"]["tests"]["items"]["properties"]["fixtures"]["items"])
        self.assertEqual(prompt["service_schemas"]["helpdesk_reply"]["outputSchema"],REPLY_OUTPUT)
        self.assertEqual(contract["schema_valid_minimal_example"]["response"],{"ok":False})
        self.assertNotIn("service_contracts",prompt["mold"])

    def test_examiner_retry_after_timeout_is_bounded_and_uses_compact_prompt(self):
        models=Mock();expected=suite_value()
        models.generate.side_effect=[ModelTimeoutError("request timeout"),expected]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result,expected)
        self.assertEqual(models.generate.call_count,2)
        first=models.generate.call_args_list[0]
        second=models.generate.call_args_list[1]
        self.assertEqual(first.kwargs["max_http_attempts"],1)
        self.assertLessEqual(first.kwargs["timeout_seconds"],120)
        self.assertIn("Generate the complete suite compactly",second.args[2])

    def test_focused_coverage_generation_adds_scheduled_case_and_preserves_existing_cases(self):
        data=copy.deepcopy(self.data)
        data["mold"]["rules"].extend([
            {**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W2"]},
            {**copy.deepcopy(RULES[0]),"id":"R3","workflow_ids":["W3"]}])
        data["mold"]["workflows"].extend([
            {**copy.deepcopy(WORKFLOWS[0]),"id":"W2","source_rule_ids":["R2"]},
            {**copy.deepcopy(WORKFLOWS[0]),"id":"W3","source_rule_ids":["R3"],"trigger_kinds":["schedule.daily_summary"]}])
        initial=suite_value();initial["rule_ids"]=["R1","R2","R3"];initial["workflow_ids"]=["W1","W2","W3"]
        fixed=copy.deepcopy(initial)
        for test_id,rule_id,workflow_id,kind in (("T4","R2","W2","ticket.created"),("T5","R3","W3","schedule.daily_summary")):
            fixed["tests"].append({"id":test_id,"rule_ids":[rule_id],"workflow_ids":[workflow_id],
                "events":[{"kind":kind,"payload":{}}],"required_calls":["helpdesk_reply"],
                "fixtures":[{"tool":"helpdesk_reply","arguments":{},"response":{"ok":True}}],
                "forbidden_tools":[],"expected_statuses":["handled"],"repeat":1,"money_moving":test_id=="T5"})
        def all_coverage(value):
            try:validate_suite(value,{"R1","R2","R3"},data["mold"]["workflows"],SCHEMAS)
            except ValueError as exc:raise ValidationError("examiner_contract:"+str(exc)) from None
        models=Mock();models.generate.side_effect=[initial,{"tests":fixed["tests"][3:]}]
        result=generate_examiner_suite(models,data,CONTEXT,self.records,all_coverage)
        self.assertEqual(result["tests"][:3],initial["tests"])
        self.assertEqual(len(result["tests"]),5)
        self.assertEqual(result["tests"][-1]["repeat"],2)
        self.assertNotIn(result["tests"][-1]["id"],[test["id"] for test in initial["tests"]])
        self.assertEqual(models.generate.call_count,2)
        coverage_prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertIn("trigger:W3:schedule.daily_summary",{row["id"] for row in coverage_prompt["obligations"]})
        self.assertEqual(models.generate.call_args_list[1].kwargs["output_schema"]["properties"]["tests"]["maxItems"],2)
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertTrue(any(row.get("outcome")=="focused_coverage_cases_merged" for row in rows))

    def test_focused_repair_contract_keeps_service_calls_out_of_events_and_asserts_order(self):
        data=copy.deepcopy(self.data)
        tools=["helpdesk_get_ticket","payments_get_order","helpdesk_customer_returns",
               "helpdesk_set_status","helpdesk_reply"]
        data["mold"]["workflows"][0]["steps"]=[
            {"sequence":i+1,"tool":tool,"purpose":"Required workflow step"}
            for i,tool in enumerate(tools)]
        data["mold"]["workflows"][0]["source_rule_ids"]=["R1"]
        initial=suite_value()
        repaired={"id":"T4","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T-new"}}],
            "required_calls":["helpdesk_customer_returns"],"ordered_calls":tools,
            "fixtures":[{"tool":tool,"arguments":{},"response":{"ok":True}} for tool in tools],
            "forbidden_tools":[],"expected_statuses":["handled"],"repeat":1,"money_moving":False}
        models=Mock();models.generate.side_effect=[initial,{"tests":[repaired]}]
        def complete(value):
            validate_suite(value,{"R1"},data["mold"]["workflows"],None)
        result=generate_examiner_suite(models,data,CONTEXT,self.records,complete)
        self.assertEqual(result["tests"][:3],initial["tests"])
        self.assertEqual(result["tests"][-1]["workflow_ids"],["W1"])
        self.assertEqual(result["tests"][-1]["ordered_calls"],tools)
        request=json.loads(models.generate.call_args_list[1].args[2])
        schema=models.generate.call_args_list[1].kwargs["output_schema"]["properties"]["tests"]["items"]
        self.assertEqual(len(request["obligations"]),2)
        self.assertTrue({"workflow_ids","fixtures","ordered_calls"}.issubset(schema["required"]))
        # The focused case must include a mock response for each distinct
        # operation in the requested complete order, so the provider cannot
        # return a partial ordering/fixture set that the merge later discards.
        self.assertEqual(schema["properties"]["fixtures"]["minItems"],1)
        self.assertEqual(schema["properties"]["fixtures"]["items"]["properties"]["tool"]["enum"],sorted(set(tools)))
        self.assertEqual(schema["properties"]["ordered_calls"]["minItems"],1)
        self.assertTrue(request["focused_case_contract"]["one_incoming_trigger_event_per_case"])
        self.assertTrue(request["focused_case_contract"]["never_use_service_operations_as_incoming_events"])
        self.assertIn("never put a service operation",EXAMINER_COVERAGE_REPAIR_SYSTEM.lower())

    def test_focused_fixture_validation_is_scoped_to_each_case_in_mixed_batch(self):
        obligations=[{"kind":"order","operation_order":["returns_read","payments_refund"]},
                     {"kind":"order","operation_order":["returns_read","payments_credit"]}]
        schema=_focused_case_schema(2,obligations)["properties"]["tests"]["items"]
        self.assertEqual(schema["properties"]["fixtures"]["minItems"],1)
        first={"ordered_calls":["returns_read","payments_refund"],"fixtures":[
            {"tool":"returns_read","response":{"ok":True}},
            {"tool":"payments_refund","response":{"ok":True}}]}
        second={"ordered_calls":["returns_read","payments_credit"],"fixtures":[
            {"tool":"returns_read","response":{"ok":True}},
            {"tool":"payments_credit","response":{"ok":True}}]}
        self.assertEqual(_missing_case_fixture_tools(first),[])
        self.assertEqual(_missing_case_fixture_tools(second),[])
        second["fixtures"].pop()
        self.assertEqual(_missing_case_fixture_tools(second),["payments_credit"])

    def test_fixture_repair_schema_requires_exact_missing_tool_for_workflow_obligation(self):
        # Workflow/trigger coverage can carry no operation obligation, so the
        # correction schema must make the missing fixture requirement explicit.
        schema=_focused_case_schema(1,[{"kind":"workflow","workflow_id":"W-x"}],
            required_fixture_tools=["service_read"])["properties"]["tests"]["items"]
        self.assertIn("fixtures",schema["required"])
        self.assertEqual(schema["properties"]["fixtures"]["minItems"],1)
        self.assertEqual(schema["properties"]["fixtures"]["items"]["properties"]["tool"]["enum"],["service_read"])

    def test_focused_case_missing_own_fixture_gets_bounded_case_only_repair(self):
        data=copy.deepcopy(self.data)
        tools=["helpdesk_get_ticket","helpdesk_reply"]
        data["mold"]["workflows"][0]["steps"]=[
            {"sequence":i+1,"tool":tool,"purpose":"Workflow step"} for i,tool in enumerate(tools)]
        schemas={**SCHEMAS,"helpdesk_get_ticket":{"type":"object","properties":{"ticket_id":{"type":"string"}}}}
        data["service_schemas"]=schemas
        candidate=suite_value()
        for case in candidate["tests"]:case["required_calls"]=["helpdesk_get_ticket"]
        incomplete={"id":"T4","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T4"}}],
            "required_calls":tools,"ordered_calls":tools,
            "fixtures":[{"tool":"helpdesk_get_ticket","arguments":{"ticket_id":"T4"},"response":{"ticket_id":"T4"}}],
            "expected_statuses":["handled"]}
        corrected=copy.deepcopy(incomplete)
        corrected["fixtures"].append({"tool":"helpdesk_reply","arguments":{"ticket_id":"T4","text":"A reply"},"response":{"ok":True}})
        models=Mock();models.generate.side_effect=[candidate,{"tests":[incomplete]},{"tests":[corrected]}]
        def complete(value):validate_suite(value,{"R1"},data["mold"]["workflows"],schemas)
        result=generate_examiner_suite(models,data,CONTEXT,self.records,complete)
        self.assertEqual(models.generate.call_count,3)
        repair_schema=models.generate.call_args_list[2].kwargs["output_schema"]["properties"]["tests"]["items"]
        self.assertIn("fixtures",repair_schema["required"])
        self.assertEqual(repair_schema["properties"]["fixtures"]["items"]["properties"]["tool"]["enum"],
            ["helpdesk_get_ticket","helpdesk_reply"])
        self.assertEqual(result["tests"][-1]["fixtures"],corrected["fixtures"])
        request=json.loads(models.generate.call_args_list[2].args[2])
        self.assertEqual(request["validation_errors"],[{"test_id":"T4","path":"fixtures",
            "code":"asserted_operation_fixture_missing","missing_operation_names":["helpdesk_reply"]}])
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertTrue(any(row.get("outcome")=="focused_fixture_cases_repaired" for row in rows))

    def test_order_coverage_normalizes_supported_call_object_form(self):
        data=copy.deepcopy(self.data)
        tools=["helpdesk_get_ticket","helpdesk_reply"]
        data["mold"]["workflows"][0]["steps"]=[
            {"sequence":i+1,"tool":tool,"purpose":"Workflow step"} for i,tool in enumerate(tools)]
        candidate=suite_value()
        proposal={"tests":[{"id":"T4","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T4"}}],
            "required_calls":[{"tool":tool} for tool in tools],
            "ordered_calls":[{"tool":tool,"arguments":{},"count":1} for tool in tools],
            "fixtures":fixtures_for(tools),"expected_statuses":["handled"]}]}
        obligations=[row for row in _coverage_obligations(candidate,data["mold"]) if row["kind"]=="order"]
        self.assertEqual(len(obligations),1)
        merged,new_ids,_=_merge_focused_cases(candidate,proposal,obligations,data["mold"])
        self.assertEqual(len(new_ids),1)
        self.assertEqual(merged["tests"][-1]["ordered_calls"],proposal["tests"][0]["ordered_calls"])

    def test_coverage_repair_batches_many_rules_and_supplies_linked_workflow_context(self):
        data=copy.deepcopy(self.data)
        extra_rules=[]
        for index in range(2,7):
            rule={**copy.deepcopy(RULES[0]),"id":"R"+str(index),"workflow_ids":["W1"]}
            data["mold"]["rules"].append(rule);extra_rules.append(rule["id"])
            data["mold"]["workflows"][0]["source_rule_ids"].append(rule["id"])
        initial=suite_value()
        def complete(value):
            covered={rid for test in value["tests"] for rid in test.get("rule_ids",[])}
            missing=sorted(set(extra_rules)-covered)
            if missing:raise ValidationError("examiner_contract:uncovered_rules:"+",".join(missing))
            validate_suite(value,{"R1",*extra_rules},data["mold"]["workflows"],SCHEMAS)
        def generate(role,system,prompt,context,**kwargs):
            request=json.loads(prompt)
            self.assertEqual([workflow["id"] for workflow in request["relevant_workflows"]],["W1"])
            cases=[]
            for obligation in request["obligations"]:
                self.assertEqual(obligation["kind"],"rule")
                cases.append({"id":"model-case","rule_ids":[obligation["rule_id"]],"workflow_ids":["W1"],
                    "events":[{"kind":"ticket.created","payload":{"ticket_id":obligation["rule_id"]}}],
                    "required_calls":["helpdesk_reply"],"fixtures":[{"tool":"helpdesk_reply",
                        "arguments":{"ticket_id":obligation["rule_id"],"text":"A reply"},"response":{"ok":True}}],
                    "expected_statuses":["handled"]})
            return {"tests":cases}
        models=Mock()
        def respond(*args,**kwargs):return initial if models.generate.call_count==1 else generate(*args,**kwargs)
        models.generate.side_effect=respond
        result=generate_examiner_suite(models,data,CONTEXT,self.records,complete)
        self.assertEqual(models.generate.call_count,4)
        self.assertEqual({rid for test in result["tests"] for rid in test["rule_ids"]}&set(extra_rules),set(extra_rules))
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        starts=[row for row in rows if row.get("outcome")=="focused_coverage_started"]
        self.assertEqual([row["batch_size"] for row in starts],[2,2,1])
        self.assertEqual([row["total_uncovered_obligations"] for row in starts],[5,3,1])

    def test_coverage_obligations_include_rules_workflows_and_each_trigger(self):
        data=copy.deepcopy(self.data)
        data["mold"]["rules"].append({**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W2"]})
        data["mold"]["workflows"].append({**copy.deepcopy(WORKFLOWS[0]),"id":"W2","source_rule_ids":["R2"],
            "trigger_kinds":["schedule.daily_summary"]})
        candidate=suite_value();candidate["rule_ids"].append("R2");candidate["workflow_ids"].append("W2")
        obligations=_coverage_obligations(candidate,data["mold"])
        ids={row["id"] for row in obligations}
        self.assertIn("rule:R2",ids)
        self.assertIn("workflow:W2",ids)
        self.assertIn("trigger:W2:schedule.daily_summary",ids)

    def test_order_coverage_does_not_combine_mutually_exclusive_workflow_branches(self):
        data=copy.deepcopy(self.data)
        data["mold"]["workflows"][0]["steps"]=[
            {"sequence":1,"tool":"helpdesk_get_ticket","purpose":"Read"},
            {"sequence":2,"tool":"payments_refund","purpose":"Refund","condition":"Eligible for refund"},
            {"sequence":3,"tool":"payments_credit","purpose":"Credit","condition":"Eligible for credit"},
            {"sequence":4,"tool":"helpdesk_set_status","purpose":"Set final status"},
            {"sequence":5,"tool":"helpdesk_reply","purpose":"Reply"}]
        obligations=_coverage_obligations(suite_value(),data["mold"])
        orders=[row for row in obligations if row["kind"]=="order"]
        self.assertEqual(len(orders),1)
        self.assertEqual(orders[0]["operation_order"],["helpdesk_get_ticket","helpdesk_set_status","helpdesk_reply"])

    def test_suite_contract_accepts_more_than_ten_cases_when_required(self):
        suite=suite_value()
        for index in range(4,14):
            test=copy.deepcopy(suite["tests"][0]);test["id"]="T"+str(index)
            suite["tests"].append(test)
        validate(suite,SUITE,"examiner")
        self.assertEqual(len(suite["tests"]),13)

    def test_focused_repair_rejects_case_with_wrong_scheduled_trigger(self):
        data=copy.deepcopy(self.data)
        data["mold"]["rules"].append({**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W2"]})
        data["mold"]["workflows"].append({**copy.deepcopy(WORKFLOWS[0]),"id":"W2","source_rule_ids":["R2"],
            "trigger_kinds":["schedule.daily_summary"]})
        initial=suite_value();initial["rule_ids"].append("R2");initial["workflow_ids"].append("W2")
        wrong={"id":"T4","rule_ids":["R2"],"workflow_ids":["W2"],"events":[{"kind":"ticket.created","payload":{}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"])}
        models=Mock();models.side_effect=None;models.generate.side_effect=[initial,{"tests":[wrong]}]
        def all_coverage(value):validate_suite(value,{"R1","R2"},data["mold"]["workflows"],SCHEMAS)
        with self.assertRaisesRegex(ValidationError,"trigger_mismatch|case_does_not_cover_requested_obligation"):
            generate_examiner_suite(models,data,CONTEXT,self.records,all_coverage)

    def test_focused_coverage_keeps_valid_cases_and_records_irrelevant_cases(self):
        data=copy.deepcopy(self.data)
        data["mold"]["rules"].append({**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W2"]})
        data["mold"]["workflows"].append({"id":"W2","source_rule_ids":["R2"],
            "trigger_kinds":["schedule.daily_summary"],
            "steps":[{"sequence":1,"tool":"helpdesk_reply","purpose":"Record the summary"}]})
        initial=suite_value();initial["rule_ids"].append("R2");initial["workflow_ids"].append("W2")
        valid={"id":"model-id","rule_ids":["R2"],"workflow_ids":["W2"],
            "events":[{"kind":"schedule.daily_summary","payload":{"date":"2026-12-18"}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"]),
            "expected_statuses":["handled"]}
        irrelevant={"id":"irrelevant","rule_ids":["R1"],"workflow_ids":["W1"],
            "events":[{"kind":"ticket.created","payload":{"ticket_id":"T1"}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"],"T1"),
            "expected_statuses":["handled"]}
        def all_coverage(value):validate_suite(value,{"R1","R2"},data["mold"]["workflows"],SCHEMAS)
        models=Mock();models.generate.side_effect=[initial,{"tests":[valid,irrelevant]}]
        result=generate_examiner_suite(models,data,CONTEXT,self.records,all_coverage)
        self.assertEqual(len(result["tests"]),4)
        self.assertEqual(result["tests"][-1]["workflow_ids"],["W2"])
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        merged=next(row for row in rows if row.get("outcome")=="focused_coverage_cases_merged")
        self.assertEqual(merged["ignored_cases"][0]["case_id"],"irrelevant")

    def test_repeated_coverage_candidate_stops_without_infinite_regeneration(self):
        data=copy.deepcopy(self.data)
        rule={**copy.deepcopy(RULES[0]),"id":"R2","workflow_ids":["W2"]}
        workflow={**copy.deepcopy(WORKFLOWS[0]),"id":"W2","source_rule_ids":["R2"]}
        data["mold"]["rules"].append(rule);data["mold"]["workflows"].append(workflow)
        candidate=suite_value();candidate["rule_ids"].append("R2");candidate["workflow_ids"].append("W2")
        for test in candidate["tests"]:
            test["fixtures"]=fixtures_for(["helpdesk_reply"],test["id"])
        def coverage_validator(value):
            if "R2" not in {rid for test in value["tests"] for rid in test["rule_ids"]}:
                raise ValidationError("examiner_contract:uncovered_rules:R2")
            validate_suite(value,{"R1","R2"},data["mold"]["workflows"],SCHEMAS)
        models=Mock();models.generate.side_effect=[candidate,{"tests":[copy.deepcopy(candidate["tests"][0])]}]
        with self.assertRaisesRegex(ValidationError,"examiner_focused_coverage_failed"):
            generate_examiner_suite(models,data,CONTEXT,self.records,coverage_validator)
        self.assertEqual(models.generate.call_count,2)
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertTrue(any(row.get("outcome")=="focused_coverage_failed" for row in rows))

    def test_examiner_timeout_exhaustion_fails_closed_with_bounded_calls(self):
        models=Mock();models.generate.side_effect=[ModelTimeoutError("first"),ModelTimeoutError("second")]
        with self.assertRaisesRegex(ModelTimeoutError,"second"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(models.generate.call_count,2)
        self.assertFalse((Path(self.temp.name)/".state/examiner/experiment/order/suite.json").exists())
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertEqual(sum(row.get("outcome")=="generation_retry" for row in rows),1)

    def test_examiner_prompt_omits_irrelevant_sdk_and_duplicates_contract_once(self):
        models=Mock();models.generate.return_value=suite_value()
        data=copy.deepcopy(self.data);data["sdk"]="LARGE irrelevant SDK text"*1000
        generate_examiner_suite(models,data,CONTEXT,self.records,validator)
        prompt=json.loads(models.generate.call_args.args[2])
        serialized=json.dumps(prompt)
        self.assertNotIn("LARGE irrelevant SDK text",serialized)
        self.assertNotIn("service_contracts",json.dumps(prompt["mold"]))
        self.assertIn("outputSchema",json.dumps(prompt["service_schemas"]))

    def test_prompt_observability_records_size_and_bounded_deadline(self):
        models=Mock();models.generate.return_value=suite_value()
        generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        started=next(row for row in rows if row.get("outcome")=="generation_started")
        self.assertEqual(started["overall_deadline_seconds"],300)
        self.assertEqual(started["max_attempts"],2)
        self.assertGreater(started["input_characters"],0)
        response=next(row for row in rows if row.get("outcome")=="generation_response_received")
        self.assertEqual(response["completion_status"],"response_received_schema_validation_pending")
        self.assertGreater(response["output_characters"],0)

    def test_missing_response_is_corrected_and_passes_actual_fixture_validation(self):
        self.data["service_schemas"]["helpdesk_reply"]["outputSchema"]=REPLY_OUTPUT
        models=Mock();models.generate.side_effect=[missing_response_suite(),response_patch({"ok":True})]
        actual_validator=lambda value:validate_suite(value,{"R1"},WORKFLOWS,self.data["service_schemas"])
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,actual_validator)
        self.assertEqual(result["tests"][0]["fixtures"][0]["response"],{"ok":True})
        self.assertEqual(models.generate.call_count,2)

    def test_invalid_tool_response_schema_is_targeted_and_corrected(self):
        self.data["service_schemas"]["helpdesk_reply"]["outputSchema"]=REPLY_OUTPUT
        candidate=missing_response_suite();candidate["tests"][0]["fixtures"][0]["response"]={"wrong":True}
        models=Mock();models.generate.side_effect=[candidate,response_patch({"ok":True})]
        actual_validator=lambda value:validate_suite(value,{"R1"},WORKFLOWS,self.data["service_schemas"])
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,actual_validator)
        self.assertEqual(result["tests"][0]["fixtures"][0]["response"],{"ok":True})
        diagnostic=json.loads(models.generate.call_args_list[1].args[2])["diagnostics"][0]
        self.assertEqual(diagnostic["path"],"tests[0].fixtures[0].response.ok")
        self.assertEqual(diagnostic["expected_schema"],REPLY_OUTPUT)

    def test_correction_prompt_contains_exact_path_schema_and_missing_value(self):
        models=Mock();models.generate.side_effect=[missing_response_suite(),response_patch({"ok":True})]
        generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        correction_prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertEqual(correction_prompt["diagnostics"][0]["path"],"tests[0].fixtures[0].response")
        self.assertEqual(correction_prompt["diagnostics"][0]["actual"],"missing")
        self.assertEqual(correction_prompt["diagnostics"][0]["expected_schema"],{"type":"object","description":"Structured object returned by this service operation; null, omission, and scalar values are invalid."})
        self.assertEqual(correction_prompt["fixture_contract"]["service_contracts"]["helpdesk_reply"]["response_schema"],REPLY_OUTPUT)
        self.assertIn("previous_patch_errors",correction_prompt)

    def test_correction_that_omits_response_is_rejected_then_repaired(self):
        models=Mock();models.generate.side_effect=[missing_response_suite(),response_patch(None),response_patch({"ok":True})]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["fixtures"][0]["response"],{"ok":True})
        self.assertEqual(models.generate.call_count,3)
        retry=json.loads(models.generate.call_args_list[2].args[2])
        self.assertIn("updates.0.fields.fixtures.0.response",retry["previous_patch_errors"][0])

    def test_second_correction_gets_exact_error_and_previous_invalid_patch(self):
        bad=response_patch(None)
        models=Mock();models.generate.side_effect=[missing_response_suite(),bad,bad]
        with self.assertRaisesRegex(ValidationError,"repeated_invalid_patch"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        retry=json.loads(models.generate.call_args_list[2].args[2])
        self.assertEqual(retry["previous_invalid_patch"],bad)
        self.assertIn("updates.0.fields.fixtures.0.response",retry["previous_patch_errors"][0])

    def test_repeated_invalid_patch_is_detected_and_saved_privately(self):
        bad=response_patch(None);materially_same=copy.deepcopy(bad)
        materially_same["updates"][0]["fields"]["fixtures"][0]["arguments"]["text"]="unrelated changed value"
        models=Mock();models.generate.side_effect=[missing_response_suite(),bad,materially_same]
        with self.assertRaisesRegex(ValidationError,"repeated_invalid_patch"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        private=Path(self.temp.name)/".state/examiner-generation/product/new"
        self.assertTrue((private/"original-suite.json").exists())
        self.assertTrue((private/"correction-01-patch.json").exists())
        self.assertTrue((private/"correction-02-patch.json").exists())
        evidence=(Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(evidence[-1])["failure_category"],"repeated_invalid_patch")

    def test_invalid_status_gets_field_only_patch_and_preserves_other_tests(self):
        original=suite_value(bad_status=True);patched={"updates":[{"test_id":"T1","fields":{"expected_statuses":["deferred"]}}]}
        models=Mock();models.generate.side_effect=[original,patched]
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["tests"][0]["expected_statuses"],["deferred"])
        self.assertEqual(result["tests"][1:],original["tests"][1:])
        correction_prompt=json.loads(models.generate.call_args_list[1].args[2])
        self.assertEqual([item["test_id"] for item in correction_prompt["targets"]],["T1"])
        self.assertNotIn("T2",json.dumps(correction_prompt))
        self.assertNotIn("service_schemas",correction_prompt)
        self.assertEqual(models.generate.call_args_list[1].kwargs["max_output_tokens"],1800)
        self.assertEqual(models.generate.call_args_list[1].kwargs["timeout_seconds"],90)

    def test_missing_workflow_coverage_is_rejected(self):
        candidate=suite_value()
        candidate["workflow_ids"]=["W1","W2"]
        candidate["tests"][0]["workflow_ids"]=["W1"]
        models=Mock();models.generate.return_value=candidate
        result=generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(result["workflow_ids"],["W1"])
        self.assertEqual(models.generate.call_count,1)

    def test_suite_coverage_repair_runs_even_when_a_case_has_local_assertion_error(self):
        data=copy.deepcopy(self.data)
        rule2=copy.deepcopy(RULES[0]);rule2.update({"id":"R2","description":"Post scheduled summary."})
        workflow2={"id":"W2","source_rule_ids":["R2"],"trigger_kinds":["schedule.daily_summary"],
            "steps":[{"sequence":1,"tool":"helpdesk_reply","purpose":"Record summary completion"}],
            "success_outcome":"Summary completed.","failure_behavior":"Leave summary pending."}
        data["mold"]["rules"].append(rule2);data["mold"]["workflows"].append(workflow2)
        candidate=suite_value()
        for test in candidate["tests"]:test["workflow_ids"]=["W1"]
        candidate["tests"][0]["forbidden_tools"]=["helpdesk_reply"]
        complete=copy.deepcopy(candidate)
        complete["tests"][0]["forbidden_tools"]=[]
        complete["rule_ids"]=["R1","R2"];complete["workflow_ids"]=["W1","W2"]
        complete["tests"].append({"id":"T4","rule_ids":["R2"],"workflow_ids":["W2"],
            "events":[{"kind":"schedule.daily_summary","payload":{"date":"2026-12-18"}}],
            "required_calls":["helpdesk_reply"],"fixtures":fixtures_for(["helpdesk_reply"]),
            "expected_statuses":["handled"]})
        focused={"tests":[copy.deepcopy(complete["tests"][-1])]}
        patch={"updates":[{"test_id":"T1","fields":{"forbidden_tools":[]}}]}
        models=Mock();models.generate.side_effect=[candidate,focused,patch]
        def validator(value):
            validate_suite(value,{"R1","R2"},data["mold"]["workflows"],SCHEMAS)
        result=generate_examiner_suite(models,data,CONTEXT,self.records,validator)
        self.assertEqual(len(result["tests"]),4)
        self.assertIn("W2",result["workflow_ids"])
        self.assertIn("R2",result["rule_ids"])
        self.assertEqual(models.generate.call_count,3)
        self.assertEqual(models.generate.call_args_list[1].args[1],EXAMINER_COVERAGE_REPAIR_SYSTEM)
        repair_context=json.loads(models.generate.call_args_list[1].args[2])
        self.assertIn("workflow:W2",{item["id"] for item in repair_context["obligations"]})
        self.assertEqual([item["id"] for item in repair_context["relevant_workflows"]],["W2"])
        self.assertEqual([item["id"] for item in repair_context["relevant_rules"]],["R2"])

    def test_unknown_operation_reference_is_rejected(self):
        candidate=suite_value();candidate["tests"][0]["required_calls"]=["invented_payment_tool"]
        models=Mock();models.generate.return_value=candidate
        with self.assertRaisesRegex(ValidationError,"examiner_correction_repeated_invalid_patch"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(models.generate.call_count,3)

    def test_correction_timeout_fails_closed_and_is_recorded(self):
        models=Mock();models.generate.side_effect=[suite_value(bad_status=True),ModelError("ReadTimeout")]
        with self.assertRaisesRegex(ValidationError,"examiner_correction_timeout"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        rows=[json.loads(line) for line in (Path(self.temp.name)/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        row=next(item for item in rows if item.get("outcome")=="correction_failed")
        self.assertEqual((row["outcome"],row["failure_category"]),("correction_failed","timeout"))
        self.assertEqual(models.generate.call_count,2)

    def test_retry_exhaustion_rejects_invalid_patches(self):
        bad_patch={"updates":[{"test_id":"T1","fields":{"expected_statuses":["pending"]}}]}
        models=Mock();models.generate.side_effect=[suite_value(bad_status=True),bad_patch,bad_patch]
        with self.assertRaisesRegex(ValidationError,"examiner_correction_repeated_invalid_patch"):
            generate_examiner_suite(models,self.data,CONTEXT,self.records,validator)
        self.assertEqual(models.generate.call_count,3)

    def test_examiner_failure_prevents_candidate_creation(self):
        root=Path(self.temp.name)/"build";root.mkdir()
        (root/"runtime").mkdir();(root/"runtime/sdk.py").write_text("# offline sdk stub\n",encoding="utf-8")
        records=Records(root);store=Store(root/"state.sqlite3");models=Mock()
        models.generate.side_effect=[missing_response_suite(),response_patch(None),response_patch(None)]
        pipeline=Pipeline(root,{"max_build_attempts":1},models,records,store)
        pipeline.runtime=Mock();pipeline.discovery=Mock()
        pipeline.discovery.run.return_value=(MOLD,SCHEMAS,[])
        args={"run_id":"r","order_id":"o","kind":"new_product","request_text":"x"}
        with self.assertRaisesRegex(ValidationError,"repeated_invalid_patch"):
            pipeline.build(args,"product",Mock(),lambda *_:None)
        self.assertFalse((root/".state/candidates/product/o").exists())
        self.assertFalse((root/".state/examiner/product/o/suite.json").exists())

    def test_unsupported_mold_workflow_operation_fails_before_examiner_repair(self):
        data=copy.deepcopy(self.data)
        data["mold"]["workflows"][0]["steps"].append({"sequence":2,"tool":"ask_person","purpose":"Discovery only"})
        models=Mock();models.generate.return_value=suite_value()
        def validate_unsupported(value):
            raise ValidationError("examiner_contract:mold_workflow_unsupported_tool:W1:ask_person",
                [{"code":"mold_workflow_unsupported_tool","workflow_id":"W1","path":"workflows.steps",
                  "actual":["ask_person"]}])
        with self.assertRaisesRegex(ValidationError,"examiner_mold_workflow_unsupported_operation:ask_person"):
            generate_examiner_suite(models,data,CONTEXT,self.records,validate_unsupported)
        self.assertEqual(models.generate.call_count,1)
        rows=[json.loads(line) for line in (self.records.root/"evidence/factory-examiner-generation.jsonl").read_text().splitlines()]
        self.assertTrue(any(row.get("failure_category")=="mold_contract_unsupported_operation" for row in rows))

if __name__=="__main__":unittest.main()
