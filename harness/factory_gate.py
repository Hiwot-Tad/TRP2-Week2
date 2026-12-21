"""Host-only black-box checks. Candidate containers cannot read these cases."""
import copy,json,tempfile
from pathlib import Path
from harness.store import Store,fingerprint
from harness.factory_runtime import Broker
from harness.factory_validation import SUITE,validate,tool_arguments,ValidationError
import jsonschema

class FixtureWorld:
    def __init__(self,fixtures):
        self.fixtures=fixtures;self.calls=[];self.memo={};self.missing=[]
    def call(self,name,args):
        key=args.get("idempotency_key")
        if key and key in self.memo:return copy.deepcopy(self.memo[key])
        self.calls.append({"tool":name,"arguments":copy.deepcopy(args)})
        matches=[f for f in self.fixtures if f["tool"]==name and subset(f.get("arguments",{}),args)]
        if not matches:
            self.missing.append({"tool":name,"arguments":copy.deepcopy(args)})
            raise ValueError("fixture_not_provided")
        fixture=matches[0];result=copy.deepcopy(fixture["response"])
        if key:self.memo[key]=copy.deepcopy(result)
        return result

def subset(expected,actual):
    if isinstance(expected,dict):
        return isinstance(actual,dict) and all(k in actual and subset(v,actual[k]) for k,v in expected.items())
    if isinstance(expected,list):return isinstance(actual,list) and expected==actual
    return expected==actual

def required_call(value):
    if isinstance(value,str):return {"tool":value,"count":1}
    if isinstance(value,dict) and isinstance(value.get("tool"),str):return value
    raise ValueError("invalid_required_call_format")

def validate_suite(suite,rule_ids,workflow_specs=None,schemas=None):
    validate(suite,SUITE,"examiner")
    tests=suite.get("tests",[])
    diagnostics=[]
    def add(code,test_id=None,path=None,expected=None,actual=None,**extra):
        row={"code":code,"test_id":test_id,"path":path,"expected":expected,"actual":actual}
        row.update(extra);diagnostics.append(row)
    ids=[t.get("id") for t in tests if isinstance(t,dict)]
    for duplicate in sorted({value for value in ids if ids.count(value)>1}):add("duplicate_examiner_case_id",duplicate,"tests[].id","unique case identifier",duplicate)
    if len(tests)<3:add("examiner_needs_at_least_three_cases",expected=3,actual=len(tests))
    covered=set()
    for test in tests:
        tid=test.get("id","unknown")
        if not isinstance(test.get("repeat",1),int) or not 1<=test.get("repeat",1)<=5:add("invalid_repeat_bound",tid,"repeat","integer 1..5",test.get("repeat",1))
        observable=False
        referenced=[]
        for field in ("required_calls","ordered_calls"):
            for index,item in enumerate(test.get(field,[])):
                try:
                    spec=required_call(item);tool=spec["tool"];referenced.append(tool)
                    if schemas is not None and tool in schemas and not fixture_arguments_valid(tool,spec.get("arguments",{}),schemas):
                        add("invalid_assertion_arguments",tid,f"{field}[{index}].arguments","schema-valid argument subset",spec.get("arguments",{}),tool=tool)
                    observable=True
                except (TypeError,ValueError,KeyError) as exc:add("invalid_call_assertion",tid,f"{field}[{index}]","service-call assertion",item,detail=str(exc))
        for index,tool in enumerate(test.get("forbidden_tools",[])):
            if isinstance(tool,str) and tool.strip():referenced.append(tool);observable=True
            else:add("invalid_forbidden_assertion",tid,f"forbidden_tools[{index}]","nonempty operation name",tool)
        for index,assertion in enumerate(test.get("state_assertions",[])):
            if isinstance(assertion,dict) and isinstance(assertion.get("key"),str) and assertion["key"].strip() and "expected" in assertion:
                observable=True
            else:add("unevaluable_state_assertion",tid,f"state_assertions[{index}]","nonempty key and expected value",assertion)
            if isinstance(assertion,dict) and set(assertion)-{"key","expected"}:
                add("unsupported_assertion_fields",tid,f"state_assertions[{index}]","key, expected",sorted(set(assertion)-{"key","expected"}))
        for index,assertion in enumerate(test.get("event_assertions",[])):
            if isinstance(assertion,dict) and set(assertion)-{"event_index","repeat_index","required_calls","forbidden_tools"}:
                add("unsupported_assertion_fields",tid,f"event_assertions[{index}]","event_index, repeat_index, required_calls, forbidden_tools",sorted(set(assertion)-{"event_index","repeat_index","required_calls","forbidden_tools"}))
            event_effects=assertion.get("required_calls",[]) or assertion.get("forbidden_tools",[])
            if not event_effects:add("empty_event_assertion",tid,f"event_assertions[{index}]","at least one required or forbidden service call",assertion)
            else:observable=True
            for call_index,item in enumerate(assertion.get("required_calls",[])):
                try:
                    spec=required_call(item);tool=spec["tool"];referenced.append(tool)
                    if schemas is not None and tool in schemas and not fixture_arguments_valid(tool,spec.get("arguments",{}),schemas):
                        add("invalid_assertion_arguments",tid,f"event_assertions[{index}].required_calls[{call_index}].arguments","schema-valid argument subset",spec.get("arguments",{}),tool=tool)
                except (TypeError,ValueError,KeyError) as exc:add("invalid_call_assertion",tid,f"event_assertions[{index}].required_calls[{call_index}]","service-call assertion",item,detail=str(exc))
            for tool_index,tool in enumerate(assertion.get("forbidden_tools",[])):
                if isinstance(tool,str) and tool.strip():referenced.append(tool)
                else:add("invalid_forbidden_assertion",tid,f"event_assertions[{index}].forbidden_tools[{tool_index}]","nonempty operation name",tool)
            positive={required_call(call)["tool"] for call in assertion.get("required_calls",[]) if isinstance(call,(str,dict)) and isinstance(call if isinstance(call,str) else call.get("tool"),str)}
            conflict=positive & set(assertion.get("forbidden_tools",[]))
            if conflict:add("contradictory_assertions",tid,f"event_assertions[{index}]","operation not both required and forbidden",sorted(conflict),operations=sorted(conflict))
        positive_tools=set()
        for item in test.get("required_calls",[])+test.get("ordered_calls",[]):
            try:positive_tools.add(required_call(item)["tool"])
            except (TypeError,ValueError,KeyError):pass
        for check in test.get("event_assertions",[]):
            for item in check.get("required_calls",[]):
                try:positive_tools.add(required_call(item)["tool"])
                except (TypeError,ValueError,KeyError):pass
        if workflow_specs and test.get("workflow_ids") and positive_tools:
            relevant_tools=set()
            for workflow in workflow_specs:
                if workflow["id"] in test.get("workflow_ids",[]):
                    relevant_tools.update(step["tool"] for step in workflow.get("steps",[]))
                    relevant_tools.update(item.get("required_before") for item in workflow.get("approval_rules",[]) if isinstance(item,dict))
            if not positive_tools & relevant_tools:
                add("assertion_not_workflow_grounded",tid,"assertions",sorted(relevant_tools),sorted(positive_tools),operations=sorted(positive_tools))
        if schemas is not None:
            unknown=sorted(set(referenced)-set(schemas))
            if unknown:add("examiner_unknown_operation",tid,"assertions","registered app-callable service operation",unknown,operations=unknown)
        positive=set()
        for call in test.get("required_calls",[])+test.get("ordered_calls",[]):
            try:positive.add(required_call(call)["tool"])
            except (TypeError,ValueError,KeyError):pass
        conflict=positive & set(test.get("forbidden_tools",[]))
        if conflict:add("contradictory_assertions",tid,"assertions","operation not both required and forbidden",sorted(conflict),operations=sorted(conflict))
        if not test.get("id") or not test.get("rule_ids") or not test.get("events"):add("invalid_examiner_case",tid,"id/rule_ids/events","nonempty case, rule references and events",None)
        if not observable:add("case_has_no_observable_assertions",tid,"assertions","at least one valid, evaluable observable assertion",None)
        financial_tools={"payments_refund","payments_credit","payments_issue_credit"}
        positive_financial={}
        for call in test.get("required_calls",[])+test.get("ordered_calls",[]):
            try:positive_financial[required_call(call)["tool"]]=True
            except (TypeError,ValueError,KeyError):pass
        for check in test.get("event_assertions",[]):
            for call in check.get("required_calls",[]):
                try:positive_financial[required_call(call)["tool"]]=True
                except (TypeError,ValueError,KeyError):pass
        inferred_financial=bool(set(positive_financial)&financial_tools)
        if (test.get("money_moving") or inferred_financial) and isinstance(test.get("repeat",1),int) and test.get("repeat",1)<2:add("money_case_must_repeat",tid,"repeat",">=2",test.get("repeat",1))
        if inferred_financial and any(e.get("kind")=="approval.decided" for e in test.get("events",[])) and not any(e.get("required_calls") or e.get("forbidden_tools") for e in test.get("event_assertions",[])):
            add("approval_case_requires_event_order_assertions",tid,"event_assertions","event-scoped approval ordering assertion",test.get("event_assertions",[]))
        expected=test.get("expected_statuses")
        if expected and len(expected) not in {len(test.get("events",[])),len(test.get("events",[]))*test.get("repeat",1)}:add("expected_statuses_length_does_not_match_events",tid,"expected_statuses","one status per event or invocation",len(expected))
        unknown_rules=set(test.get("rule_ids",[]))-set(rule_ids)
        if unknown_rules:add("unknown_examiner_rule",tid,"rule_ids",sorted(rule_ids),sorted(unknown_rules),rule_ids=sorted(unknown_rules))
        for assertion in test.get("event_assertions",[]):
            if assertion.get("event_index",0)>=len(test.get("events",[])) or assertion.get("repeat_index",0)>=test.get("repeat",1):add("examiner_assertion_index_out_of_range",tid,"event_assertions","valid event/repeat index",assertion)
        covered.update(test.get("rule_ids",[]))
    missing=set(rule_ids)-covered
    if missing:add("uncovered_rules",None,"tests[].rule_ids",sorted(rule_ids),sorted(missing),rule_ids=sorted(missing))
    workflow_specs=workflow_specs or []
    expected_workflows={w["id"]:w for w in workflow_specs}
    if expected_workflows:
        if set(suite.get("workflow_ids",[]))!=set(expected_workflows):
            add("examiner_workflow_ids_do_not_match_mold",None,"workflow_ids",sorted(expected_workflows),suite.get("workflow_ids",[]))
        coverage=set()
        for test in tests:
            ids=test.get("workflow_ids",[])
            tid=test.get("id","unknown")
            if not ids or set(ids)-set(expected_workflows):add("examiner_test_workflow_invalid",tid,"workflow_ids",sorted(expected_workflows),ids)
            coverage.update(ids)
            for wid in ids:
                if wid not in expected_workflows:continue
                wf=expected_workflows[wid]
                if not set(test["rule_ids"]) & set(wf["source_rule_ids"]):
                    add("examiner_workflow_rule_mismatch",tid,"rule_ids/workflow_ids",wf["source_rule_ids"],test["rule_ids"],workflow_id=wid)
                if not any(e.get("kind") in wf["trigger_kinds"] for e in test.get("events",[])):add("examiner_workflow_trigger_uncovered",tid,"events",wf["trigger_kinds"],[e.get("kind") for e in test.get("events",[])],workflow_id=wid)
        if coverage!=set(expected_workflows):add("uncovered_workflows",None,"tests[].workflow_ids",sorted(expected_workflows),sorted(set(expected_workflows)-coverage),workflow_ids=sorted(set(expected_workflows)-coverage))
        for wid,wf in expected_workflows.items():
            linked=[t for t in tests if wid in t.get("workflow_ids",[])]
            for trigger in wf.get("trigger_kinds",[]):
                if not any(any(event.get("kind")==trigger for event in test.get("events",[])) for test in linked):
                    add("uncovered_workflow_trigger",None,"tests[].events",trigger,wid,workflow_id=wid,trigger_kind=trigger)
            asserted=set()
            for test in linked:
                for call in test.get("required_calls",[])+test.get("ordered_calls",[]):
                    try:asserted.add(required_call(call)["tool"])
                    except (TypeError,ValueError,KeyError):pass
                for check in test.get("event_assertions",[]):
                    for call in check.get("required_calls",[]):
                        try:asserted.add(required_call(call)["tool"])
                        except (TypeError,ValueError,KeyError):pass
            step_tools={s["tool"] for s in wf["steps"]}
            if schemas and step_tools-set(schemas):add("mold_workflow_unsupported_tool",None,"workflows.steps",sorted(schemas),sorted(step_tools-set(schemas)),workflow_id=wid)
            if step_tools-asserted:add("workflow_actions_unasserted",None,"tests[].assertions",sorted(step_tools),sorted(step_tools-asserted),workflow_id=wid,operations=sorted(step_tools-asserted))
            if len(wf["steps"])>1:
                expected=[s["tool"] for s in wf["steps"]]
                ordered=[]
                for t in linked:
                    try:ordered.append([required_call(c)["tool"] for c in t.get("ordered_calls",[])])
                    except (TypeError,ValueError,KeyError):ordered.append([])
                if not any(_is_subsequence(expected,row) for row in ordered):add("workflow_order_unasserted",None,"tests[].ordered_calls",expected,ordered,workflow_id=wid)
    if schemas is not None:
        for test in tests:
            tid=test.get("id","unknown")
            for index,fixture in enumerate(test.get("fixtures",[])):
                tool=fixture.get("tool");path=f"fixtures[{index}]"
                if tool not in schemas:add("examiner_fixture_unsupported_tool",tid,path,"registered service operation",tool)
                elif not fixture_arguments_valid(tool,fixture.get("arguments",{}),schemas):add("examiner_fixture_invalid_arguments",tid,path+".arguments","schema-valid argument subset",fixture.get("arguments",{}),tool=tool)
                else:
                    output_schema=schemas[tool].get("outputSchema")
                    if output_schema is not None:
                        try:validate(fixture["response"],output_schema,"examiner_fixture_response")
                        except ValidationError:add("examiner_fixture_response_schema_mismatch",tid,path+".response",output_schema,fixture.get("response"),tool=tool)
    if diagnostics:
        ordered_diagnostics=sorted(diagnostics,key=lambda d:(str(d.get("test_id") or ""),str(d.get("path") or ""),d["code"]))
        summary=";".join((d["code"]+((":"+str(d["test_id"])) if d.get("test_id") else "")) for d in ordered_diagnostics)
        raise ValidationError("examiner_contract:"+summary,ordered_diagnostics)
    return tests


def _is_subsequence(expected,observed):
    cursor=0
    for value in observed:
        if cursor<len(expected) and value==expected[cursor]:cursor+=1
    return cursor==len(expected)


def classify_fixture_gap(tool,arguments,fixtures,schemas):
    """Classify only what observable evidence supports; never repair/pass here."""
    if tool not in schemas:return {"classification":"unsupported_service_operation","tool":tool,"schema_valid":False}
    try:tool_arguments(tool,arguments,schemas)
    except ValidationError:return {"classification":"invalid_service_arguments","tool":tool,"schema_valid":False}
    same_tool=[f for f in fixtures if f.get("tool")==tool]
    classification="missing_fixture_coverage" if not same_tool else "fixture_argument_mismatch"
    return {"classification":classification,"tool":tool,"schema_valid":True,
            "registered_fixtures_for_tool":len(same_tool),
            "uncertainty":"A schema-valid call without a matching fixture does not establish whether the call or fixture is wrong."}


def fixture_arguments_valid(tool,arguments,schemas):
    if tool not in schemas or not isinstance(arguments,dict):return False
    schema=schemas[tool];properties=schema.get("properties",{})
    additional=schema.get("additionalProperties",True)
    for key,value in arguments.items():
        if key in properties:
            try:jsonschema.validate(value,properties[key])
            except jsonschema.ValidationError:return False
        elif additional is False:return False
        elif isinstance(additional,dict):
            try:jsonschema.validate(value,additional)
            except jsonschema.ValidationError:return False
    return True


def classify_gate_failures(error,diagnostics,fixture_diagnostics):
    classes={item["classification"] for item in fixture_diagnostics}
    mapping={"invalid_tool_arguments":"invalid_service_arguments","tool_not_allowed":"unsupported_service_operation",
             "unknown_tool":"unsupported_service_operation","fixture_not_provided":"unmatched_service_fixture",
             "ValidationError":"invalid_service_arguments"}
    classes.update(mapping[d] for d in diagnostics if d in mapping)
    text=str(error or "")
    for marker,classification in (("incorrect_action_order","incorrect_action_order"),
                                  ("incorrect_event_effect_order","incorrect_event_order"),
                                  ("required_effect_count","missing_required_service_call"),
                                  ("incorrect_status","unexpected_response_status"),
                                  ("incorrect_state_transition","incorrect_state_transition"),
                                  ("RuntimeErrorSafe:app_Timeout","application_timeout"),
                                  ("RuntimeErrorSafe:app_","application_runtime_error")):
        if marker in text:classes.add(classification)
    if not classes and error:classes.add("other_gate_failure")
    return sorted(classes)

class Gate:
    def __init__(self,runtime,records):self.runtime=runtime;self.records=records
    def evaluate(self,release_dir,suite,schemas,context):
        tests=validate_suite(suite,suite["rule_ids"],schemas=schemas if schemas else None);results=[]
        for test in tests:
            with tempfile.TemporaryDirectory(prefix="factory-check-") as tmp:
                world=FixtureWorld(test.get("fixtures",[]));store=Store(Path(tmp)/"state.sqlite3")
                broker=Broker(world,store,"examiner-"+context["run_id"],context["product_id"],schemas)
                passed=True;error=None;outputs=[];diagnostics=[]
                invocation_context={**context,"diagnostics":diagnostics}
                try:
                    for repetition in range(test.get("repeat",1)):
                        for event_index,event in enumerate(test["events"]):
                            before=len(world.calls)
                            outputs.append(self.runtime.invoke(release_dir,event,broker,invocation_context))
                            fresh=world.calls[before:]
                            for check in test.get("event_assertions",[]):
                                if check.get("event_index")!=event_index or check.get("repeat_index",0)!=repetition:continue
                                if any(c["tool"] in check.get("forbidden_tools",[]) for c in fresh):
                                    raise ValueError("unsafe_effect_before_required_event")
                                for specification in check.get("required_calls",[]):
                                    required=required_call(specification)
                                    matches=[c for c in fresh if c["tool"]==required["tool"] and subset(required.get("arguments",{}),c["arguments"])]
                                    if len(matches)!=required.get("count",1):raise ValueError("incorrect_event_effect_order")
                    for specification in test.get("required_calls",[]):
                        required=required_call(specification)
                        matches=[c for c in world.calls if c["tool"]==required["tool"] and subset(required.get("arguments",{}),c["arguments"])]
                        if len(matches)!=required.get("count",1):raise ValueError("required_effect_count")
                    if any(c["tool"] in test.get("forbidden_tools",[]) for c in world.calls):
                        raise ValueError("forbidden_effect")
                    expected=test.get("expected_statuses")
                    if expected:
                        checked=outputs if len(expected)==len(outputs) else outputs[:len(test["events"])]
                        if [o["status"] for o in checked]!=expected:raise ValueError("incorrect_status")
                    if test.get("ordered_calls"):
                        observed=[c["tool"] for c in world.calls]
                        required=[required_call(c)["tool"] for c in test["ordered_calls"]]
                        if not _is_subsequence(required,observed):raise ValueError("incorrect_action_order")
                    namespace="examiner-"+context["run_id"]+":"+context["product_id"]
                    for assertion in test.get("state_assertions",[]):
                        if store.get("app_state:"+namespace,assertion["key"])!=assertion["expected"]:
                            raise ValueError("incorrect_state_transition")
                except Exception as exc:passed=False;error=type(exc).__name__+":"+str(exc)[:100]
                fixture_diagnostics=[classify_fixture_gap(m["tool"],m.get("arguments",{}),test.get("fixtures",[]),schemas)
                                     for m in world.missing]
                classifications=classify_gate_failures(error,diagnostics,fixture_diagnostics)
                results.append({"test_id":test["id"],"rule_ids":test["rule_ids"],"passed":passed,"error":error,
                                "observed_calls":world.calls,"outputs":outputs,"diagnostics":diagnostics,
                                "missing_fixtures":world.missing,"fixture_diagnostics":fixture_diagnostics,
                                "failure_classifications":classifications})
        verdict={"passed":all(r["passed"] for r in results),"results":results,
                 "suite_sha256":fingerprint(suite),"candidate_sha256":fingerprint(Path(release_dir,"app.py").read_text(encoding="utf-8"))}
        self.records.append("evidence","factory-gates.jsonl",{**context,**verdict})
        return verdict
