"""Host-only black-box checks. Candidate containers cannot read these cases."""
import copy,json,tempfile
from pathlib import Path
from harness.store import Store,fingerprint
from harness.factory_runtime import Broker

class FixtureWorld:
    def __init__(self,fixtures):
        self.fixtures=fixtures;self.calls=[];self.memo={}
    def call(self,name,args):
        key=args.get("idempotency_key")
        if key and key in self.memo:return copy.deepcopy(self.memo[key])
        self.calls.append({"tool":name,"arguments":copy.deepcopy(args)})
        matches=[f for f in self.fixtures if f["tool"]==name and subset(f.get("arguments",{}),args)]
        if not matches:raise ValueError("fixture_not_provided")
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

def validate_suite(suite,rule_ids):
    tests=suite.get("tests",[])
    if len(tests)<3:raise ValueError("examiner_needs_at_least_three_cases")
    covered=set()
    for test in tests:
        if not isinstance(test.get("repeat",1),int) or not 1<=test.get("repeat",1)<=5:raise ValueError("invalid_repeat_bound")
        for item in test.get("required_calls",[]):required_call(item)
        for assertion in test.get("event_assertions",[]):
            for item in assertion.get("required_calls",[]):required_call(item)
        if not test.get("id") or not test.get("rule_ids") or not test.get("events"):
            raise ValueError("invalid_examiner_case")
        if not test.get("required_calls") and not test.get("forbidden_tools"):
            raise ValueError("case_has_no_observable_assertions")
        financial_tools={"payments_refund","payments_credit","payments_issue_credit"}
        inferred_financial=any(required_call(c).get("tool") in financial_tools for c in test.get("required_calls",[]))
        if (test.get("money_moving") or inferred_financial) and test.get("repeat",1)<2:
            raise ValueError("money_case_must_repeat")
        if inferred_financial and any(e.get("kind")=="approval.decided" for e in test["events"]) and not test.get("event_assertions"):
            raise ValueError("approval_case_requires_event_order_assertions")
        expected=test.get("expected_statuses")
        if expected and len(expected) not in {len(test["events"]),len(test["events"])*test.get("repeat",1)}:
            raise ValueError("expected_statuses_length_does_not_match_events")
        covered.update(test["rule_ids"])
    missing=set(rule_ids)-covered
    if missing:raise ValueError("uncovered_rules:"+",".join(sorted(missing)))
    return tests

class Gate:
    def __init__(self,runtime,records):self.runtime=runtime;self.records=records
    def evaluate(self,release_dir,suite,schemas,context):
        tests=validate_suite(suite,suite["rule_ids"]);results=[]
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
                except Exception as exc:passed=False;error=type(exc).__name__+":"+str(exc)[:100]
                results.append({"test_id":test["id"],"rule_ids":test["rule_ids"],"passed":passed,"error":error,
                                "observed_calls":world.calls,"outputs":outputs,"diagnostics":diagnostics})
        verdict={"passed":all(r["passed"] for r in results),"results":results,
                 "suite_sha256":fingerprint(suite),"candidate_sha256":fingerprint(Path(release_dir,"app.py").read_text(encoding="utf-8"))}
        self.records.append("evidence","factory-gates.jsonl",{**context,**verdict})
        return verdict
