"""Stage-specific validation and bounded model correction; no service execution."""
import json
import hashlib
import jsonschema
from harness.factory_models import StructuredOutputError

TEXT={"type":"string","minLength":1}
MAX_PLAN_QUESTIONS=32
MAX_STRUCTURED_ATTEMPTS=3
QUESTION={"type":"object","required":["persona_id","question"],"properties":{"persona_id":TEXT,"question":{"type":"string","minLength":1,"maxLength":500}}}
PLAN={"type":"object","required":["questions"],"properties":{
 "questions":{"type":"array","maxItems":MAX_PLAN_QUESTIONS,"items":QUESTION},
 "policy_reads":{"type":"array","maxItems":8,"items":{"type":"object"}},
 "practice_reads":{"type":"array","maxItems":3,"items":{"type":"object","required":["tool","arguments"],"properties":{"tool":TEXT,"arguments":{"type":"object"}}}}}}
WORKFLOW_STEP={"type":"object","required":["sequence","tool","purpose"],"properties":{
 "sequence":{"type":"integer","minimum":1},"tool":TEXT,"purpose":TEXT,"condition":{"type":"string"}}}
STATE_TRANSITION={"type":"object","required":["from","to","trigger"],"properties":{
 "from":TEXT,"to":TEXT,"trigger":TEXT,"condition":{"type":"string"}},"additionalProperties":False}
APPROVAL_RULE={"type":"object","required":["rule_id","condition","approver_role","channel","required_before"],"properties":{
 "rule_id":{"type":"string","pattern":"^R[1-9][0-9]*$"},"condition":TEXT,"approver_role":TEXT,"channel":TEXT,"required_before":TEXT},"additionalProperties":False}
WORKFLOW={"type":"object","required":["id","source_rule_ids","trigger_kinds","preconditions","steps","approval_rules","state_transitions","postconditions","exception_handling","success_outcome","failure_behavior","duplicate_behavior"],"properties":{
 "id":{"type":"string","pattern":"^W[1-9][0-9]*$"},"source_rule_ids":{"type":"array","minItems":1,"uniqueItems":True,"items":{"type":"string","pattern":"^R[1-9][0-9]*$"}},"trigger_kinds":{"type":"array","minItems":1,"uniqueItems":True,"items":TEXT},
 "preconditions":{"type":"array","minItems":1,"items":TEXT},"steps":{"type":"array","minItems":1,"items":WORKFLOW_STEP},
 "approval_rules":{"type":"array","items":APPROVAL_RULE},"state_transitions":{"type":"array","items":STATE_TRANSITION},
 "postconditions":{"type":"array","minItems":1,"items":TEXT},"exception_handling":{"type":"array","minItems":1,"items":TEXT},
 "success_outcome":TEXT,"failure_behavior":TEXT,"duplicate_behavior":TEXT}}
RULE={"type":"object","required":["id","description","evidence_sources","category","status","applicability_conditions",
 "required_behavior","approval_requirements","system_dependencies","workflow_ids","verification_requirements"],"properties":{
 "id":{"type":"string","pattern":"^R[1-9][0-9]*$"},"description":TEXT,
 "evidence_sources":{"type":"array","minItems":1,"uniqueItems":True,"items":TEXT},
 "category":{"enum":["operational","global_policy","informational"]},
 "status":{"enum":["confirmed","assumption","unresolved"]},
 "applicability_conditions":{"type":"array","items":TEXT},"required_behavior":{"type":"array","minItems":1,"items":TEXT},
 "approval_requirements":{"type":"array","items":TEXT},"system_dependencies":{"type":"array","items":TEXT},
 "workflow_ids":{"type":"array","uniqueItems":True,"items":{"type":"string","pattern":"^W[1-9][0-9]*$"}},
 "verification_requirements":{"type":"array","items":TEXT},"non_workflow_reason":{"type":"string"}}}
OPEN_QUESTION={"type":"object","required":["id","question","impact","owner_role","critical","affected_rule_ids"],"properties":{
 "id":{"type":"string","pattern":"^U[1-9][0-9]*$"},"question":TEXT,"impact":TEXT,"owner_role":TEXT,"critical":{"type":"boolean"},
 "affected_rule_ids":{"type":"array","uniqueItems":True,"items":{"type":"string","pattern":"^R[1-9][0-9]*$"}}}}
CONFLICT={"type":"object","required":["id","rule_ids","status","reason","resolution","owner_role","critical","resolution_sources"],"properties":{
 "id":{"type":"string","pattern":"^C[1-9][0-9]*$"},"rule_ids":{"type":"array","minItems":2,"uniqueItems":True,"items":{"type":"string","pattern":"^R[1-9][0-9]*$"}},
 "status":{"enum":["resolved","unresolved"]},"reason":TEXT,"resolution":{"type":"string"},"owner_role":{"type":"string"},
 "critical":{"type":"boolean"},"resolution_sources":{"type":"array","items":TEXT}}}
MOLD={"type":"object","required":["rules","defaults","workflows","event_kinds","open_questions","conflicts"],"properties":{
 "rules":{"type":"array","minItems":1,"items":RULE},
 "defaults":{"type":"array","items":{"type":"object","required":["decision","reason","needs_confirmation"],"properties":{"decision":TEXT,"reason":TEXT,"needs_confirmation":{"type":"boolean"}}}},
 "workflows":{"type":"array","minItems":1,"maxItems":64,"items":WORKFLOW},
 "follow_up_questions":{"type":"array","maxItems":10,"items":QUESTION},
 "open_questions":{"type":"array","items":OPEN_QUESTION},"conflicts":{"type":"array","items":CONFLICT},
 **{key:TEXT for key in ("name","summary","timezone","currency")},
 "event_kinds":{"type":"array","minItems":1,"items":TEXT},
 "success_criteria":{"type":"array","items":TEXT}}}
BUILDER={"type":"object","required":["app_source","implementation_plan"],"properties":{
 "app_source":{"type":"string","minLength":21,"maxLength":149999},"implementation_notes":{"type":"string"},
 "implementation_plan":{"type":"array","minItems":1,"maxItems":64,"items":{"type":"object",
  "required":["workflow_id","handler_name","trigger_kinds","operations"],"properties":{
   "workflow_id":TEXT,"handler_name":{"type":"string","pattern":"^[A-Za-z_]\\w*$"},
   "trigger_kinds":{"type":"array","minItems":1,"items":TEXT},
   "operations":{"type":"array","minItems":1,"items":TEXT}}}}}}
CALL={"oneOf":[TEXT,{"type":"object","required":["tool"],"properties":{"tool":TEXT,"arguments":{"type":"object"},"count":{"type":"integer","minimum":0}}}]}
ASSERTION={"type":"object","required":["event_index"],"properties":{"event_index":{"type":"integer","minimum":0},"repeat_index":{"type":"integer","minimum":0},"required_calls":{"type":"array","items":CALL},"forbidden_tools":{"type":"array","items":TEXT}}}
SUITE={"type":"object","required":["tests"],"properties":{"rule_ids":{"type":"array","items":TEXT},"workflow_ids":{"type":"array","items":TEXT},"tests":{"type":"array","minItems":3,"maxItems":64,"items":{"type":"object","required":["id","rule_ids","events"],"properties":{
 "id":TEXT,"rule_ids":{"type":"array","minItems":1,"items":TEXT},"repeat":{"type":"integer","minimum":1,"maximum":5},"money_moving":{"type":"boolean"},
 "events":{"type":"array","minItems":1,"items":{"type":"object","properties":{"kind":TEXT,"payload":{"type":"object"},"virtual_now":TEXT}}},
 "workflow_ids":{"type":"array","minItems":1,"items":TEXT},
 "fixtures":{"type":"array","items":{"type":"object","required":["tool","response"],"properties":{
  "tool":TEXT,"arguments":{"type":"object"},
  "response":{"type":"object","description":"Structured object returned by this service operation; null, omission, and scalar values are invalid."}},
  "additionalProperties":False}},
 "ordered_calls":{"type":"array","minItems":1,"items":CALL},
 "state_assertions":{"type":"array","items":{"type":"object","required":["key","expected"],"properties":{"key":TEXT,"expected":{}}}},
 "required_calls":{"type":"array","items":CALL},"forbidden_tools":{"type":"array","items":TEXT},
 "expected_statuses":{"type":"array","items":{"enum":["handled","deferred","rejected"]}},"event_assertions":{"type":"array","items":ASSERTION}}}}}}

class ValidationError(ValueError):
    def __init__(self,message,diagnostics=None):
        super().__init__(message);self.diagnostics=list(diagnostics or [])

def schema_diagnostics(value,schema,stage="validation"):
    """Collect all structural failures with stable paths, codes and type expectations."""
    errors=list(jsonschema.Draft202012Validator(schema).iter_errors(value))
    # For discriminator-style oneOf schemas, report the selected branch's real
    # field errors instead of the unhelpful summary "oneOf failed". Examiner
    # patch updates use test_id as that stable discriminator.
    expanded=[]
    for error in errors:
        if error.validator=="oneOf" and isinstance(error.instance,dict):
            branches=error.schema.get("oneOf",[])
            selected=[branch for branch in branches
                      if branch.get("properties",{}).get("test_id",{}).get("const")==error.instance.get("test_id")]
            if len(selected)==1:
                branch_errors=list(jsonschema.Draft202012Validator(selected[0]).iter_errors(error.instance))
                for branch_error in branch_errors:
                    branch_error.absolute_path.extendleft(reversed(error.absolute_path))
                expanded.extend(branch_errors)
                continue
        expanded.append(error)
    errors=expanded
    def kind(item):
        if item is None:return "null"
        if isinstance(item,bool):return "boolean"
        if isinstance(item,dict):return "object"
        if isinstance(item,list):return "array"
        if isinstance(item,str):return "string"
        if isinstance(item,int):return "integer"
        if isinstance(item,float):return "number"
        return type(item).__name__
    diagnostics=[]
    for error in errors:
        path=list(error.absolute_path)
        path_text="".join(("["+str(part)+"]") if isinstance(part,int) else (("." if i else "")+str(part)) for i,part in enumerate(path)) or "$"
        base={"stage":stage,"path":path_text,"constraint":error.validator,"expected":error.validator_value}
        if error.validator=="required" and isinstance(error.instance,dict):
            for field in sorted(set(error.validator_value)-set(error.instance)):
                diagnostics.append({**base,"code":"required_field_missing","path":path_text+"."+field,
                                    "expected_schema":error.schema.get("properties",{}).get(field,{}),"actual":"missing"})
        elif error.validator=="minItems":
            diagnostics.append({**base,"code":"collection_below_minimum","actual_count":len(error.instance) if isinstance(error.instance,list) else None})
        elif error.validator=="maxItems":
            diagnostics.append({**base,"code":"collection_above_maximum","actual_count":len(error.instance) if isinstance(error.instance,list) else None})
        elif error.validator=="type":
            expected=error.validator_value if isinstance(error.validator_value,list) else [error.validator_value]
            diagnostics.append({**base,"code":"wrong_type","expected":expected,"actual_type":kind(error.instance)})
        elif error.validator=="enum":
            diagnostics.append({**base,"code":"value_not_allowed","actual":error.instance})
        elif error.validator=="pattern":
            diagnostics.append({**base,"code":"identifier_pattern_mismatch","actual":error.instance})
        else:
            diagnostics.append({**base,"code":"schema_constraint_failed","actual_type":kind(error.instance),"message":error.message})
    return diagnostics

def validate(value,schema,stage):
    diagnostics=schema_diagnostics(value,schema,stage)
    if diagnostics:
        def old_path(path):
            import re
            return re.sub(r"\[(\d+)\]",r".\1",path)
        parts=[]
        for item in diagnostics:
            path=old_path(item.get("path","$"))
            if item["code"]=="wrong_type":
                parts.append(f"{path}:type expected={item.get('expected',['unknown'])[0]} actual={item.get('actual_type','unknown')}")
            elif item["code"]=="required_field_missing":
                field=item.get("path","").rsplit(".",1)[-1]
                parts.append(f"{old_path(item.get('path','').rsplit('.',1)[0])}:required missing={field}")
            elif item["code"]=="collection_below_minimum":
                parts.append(f"{path}:minItems constraint=minItems")
            else:parts.append(f"{item['code']}@{path}")
        summary=";".join(parts)
        raise ValidationError(stage+":schema_invalid:"+summary,diagnostics)
    return value

def tool_arguments(tool,arguments,schemas):
    if tool not in schemas:raise ValidationError("tool_arguments:unknown_tool")
    return validate(arguments,schemas[tool],"tool_arguments:"+tool)

def generate_validated(models,role,system,user,context,validator,stage,records=None,output_schema=None,preservation_baseline=None):
    """At most two structured corrections, within the existing per-order budget.

    Only shape/parse errors are retried. Auth, quota and transport failures escape.
    Correction is sent to the same role, never leaking examiner cases to builders.
    """
    prompt=user
    previous_output_hash=None;previous_error_keys=None;previous_candidate=None
    baseline=preservation_baseline
    for attempt in range(MAX_STRUCTURED_ATTEMPTS):
        try:
            result=models.generate(role,system,prompt,context,output_schema=output_schema)
            if baseline is None and attempt == 0 and isinstance(result,(dict,list)):
                baseline=result
            validator(result)
            if records is not None and attempt:
                records.append("evidence","factory-validation.jsonl",{**context,"stage":stage,"role":role,
                    "attempt":attempt+1,"validation":"passed","correction_cycles":attempt})
            return result
        except (StructuredOutputError,ValidationError) as exc:
            code=str(exc)
            diagnostics=getattr(exc,"diagnostics",[]) or [{"code":"validation_error","path":"$","message":code}]
            error_keys={json.dumps({k:d.get(k) for k in ("code","path","rule_id","workflow_id")},sort_keys=True) for d in diagnostics}
            candidate=locals().get("result")
            output_hash=hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest() if isinstance(candidate,(dict,list)) else None
            resolved=sorted(previous_error_keys-error_keys) if previous_error_keys is not None else []
            introduced=sorted(error_keys-previous_error_keys) if previous_error_keys is not None else []
            no_progress=previous_error_keys is not None and error_keys==previous_error_keys
            if records is not None:
                records.append("evidence","factory-validation.jsonl",{**context,"stage":stage,"role":role,"attempt":attempt+1,"error":code,
                    "diagnostics":diagnostics,"resolved_since_previous":resolved,"introduced_since_previous":introduced,
                    "candidate_sha256":output_hash,"exhausted":attempt==MAX_STRUCTURED_ATTEMPTS-1,
                    "baseline_sha256":hashlib.sha256(json.dumps(baseline,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest() if isinstance(baseline,(dict,list)) else None})
            if no_progress:
                raise ValidationError(stage+":correction_limit:no_progress:"+code,diagnostics) from None
            if output_hash is not None and output_hash==previous_output_hash:
                raise ValidationError(stage+":repeated_candidate:"+code,diagnostics) from None
            if attempt==MAX_STRUCTURED_ATTEMPTS-1:raise ValidationError(stage+":correction_limit:"+code,diagnostics) from None
            repair="\nCORRECTION REQUIRED. Resolve ALL diagnostics in this report in one correction. Return the complete corrected object. Preserve valid rules, evidence, workflow IDs, mappings, stakeholder requirements, approvals and service dependencies. Do not invent business rules, identifiers, tools, thresholds or evidence. Do not remove requirements to make validation pass. Revalidate all structural and semantic constraints.\nCOMPLETE VALIDATION SUMMARY:\n"+code+"\nSTRUCTURED VALIDATION REPORT:\n"+json.dumps(diagnostics,ensure_ascii=False,separators=(",",":"))
            if isinstance(candidate,(dict,list)):
                previous_candidate=candidate
                repair+="\nLATEST CANDIDATE TO REPAIR (preserve valid content):\n"+json.dumps(candidate,ensure_ascii=False,separators=(",",":"))
            if isinstance(baseline,(dict,list)) and baseline is not candidate:
                repair+="\nVALIDATION BASELINE (content and valid mappings must remain unless a diagnostic or new evidence requires a change):\n"+json.dumps(baseline,ensure_ascii=False,separators=(",",":"))
            if output_schema is not None:
                repair+="\nAUTHORITATIVE OUTPUT SCHEMA:\n"+json.dumps(output_schema,ensure_ascii=False,separators=(",",":"))
            prompt=user+repair
            previous_output_hash=output_hash;previous_error_keys=error_keys
