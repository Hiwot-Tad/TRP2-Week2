"""Report the frozen complex challenge, keeping release failure separate from diagnostics."""
import json,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
result=json.loads((ROOT/"evidence/complex-local-challenge.json").read_text(encoding="utf-8"))
baseline=json.loads((ROOT/"evidence/complex-local-challenge-baseline.json").read_text(encoding="utf-8"))
private=Path(result["artifacts"])
communications=[]
for case in result["cases"]:
 replies=[e["arguments"].get("text","") for e in result["effects"] if e["case_id"]==case["case_id"] and e["tool"]=="helpdesk_reply"]
 cited=any(re.search(r"\bR(?:1[0-4]|[1-9])\b",text) for text in replies)
 signed=any("Summit Support" in text for text in replies)
 communications.append({"case_id":case["case_id"],"reply_count":len(replies),"rule_citation":cited,"signature":signed,
                        "passed":bool(replies) and cited and signed})
full=sum(c["passed"] and next(r["passed"] for r in communications if r["case_id"]==c["case_id"]) for c in result["cases"])
result["communication_checks"]=communications
result["full_checked_cases_passed"]=full
result["evaluation_note"]="Communication checks were computed from recorded effects against pre-published R14, separately from the original basic amount/status/remedy checks."
(ROOT/"evidence/complex-local-challenge.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
# Copy only redacted/synthetic evidence; never keys, full state or credentials.
for source,name in [(private/"ledger/factory-stages.jsonl","complex-challenge-model-stages.jsonl"),
                    (private/"diagnostic-extraction.json","complex-diagnostic-provenance.json")]:
 if source.exists():shutil.copyfile(source,ROOT/"evidence"/name)
initial=next((private/".state/candidates").iterdir())/"complex-new"
if (initial/"app.py").exists():shutil.copyfile(initial/"app.py",ROOT/"evidence/complex-unreleased-candidate.py")
mold=json.loads((initial/"MOLD.json").read_text())
gate=result.get("diagnostic_examiner_gate",{})
no_refunds=not any(e["tool"]=="payments_refund" for e in result["effects"])
no_credits=not any(e["tool"]=="payments_credit" for e in result["effects"])
initial_policies=baseline.get("policy_reads",0);diagnostic_policies=result.get("policy_reads",0)
lines=["# Complex local challenge: results and failures","",
"**Primary result: the harness did not release an app. The initial build failed on malformed builder JSON.**",
"**Separate diagnostic: the unchanged, unreleased generated code met "+str(result["cases_passed"])+"/"+str(result["cases_run"])+" basic outcome checks.**",
"Including the required customer reply/citation/signature checks, "+str(full)+"/"+str(result["cases_run"])+" met the complete set of checked expectations.",
"This is an invented local test, not a Sim Hours score or final submission.","",
"## What was tested","",
"Client: Summit Outfitters, a fictional returns desk. The challenge included 14 policy rules and 26 tickets:",
"- 21-day refund and 45-day credit windows, with an exact boundary case.",
"- A $6 label deduction, gifts, final-sale exceptions, defects and replacements.",
"- Remaining-paid caps, missing-accessory deductions and proportional kit refunds.",
"- Approval above $200, including rejected and duplicate decisions.",
"- Injury/repeat-return handoffs, missing identification and customer prompt injection.",
"- A temporary service outage, replayed tickets and daily-summary jobs.",
"- A mid-shift change: 35-day holiday returns, 5% late-credit bonus capped at remaining value, and approval above $120.",
"",
"The fresh builder was NVIDIA Nemotron Lightning; the fresh independent examiner was Gemini Flash-Lite. Author cases/expected amounts were not sent to either model or mounted into the candidate.",
"Only previously authorized free-tier provider endpoints were reachable. No Sim Hours read, connection, run or submission occurred. Remote GitHub publication was disabled.","",
"## Succeeded","",
"| Part | Observed result |","|---|---|",
"| Initial discovery | The harness asked the client people questions and produced a mold containing "+str(len(mold.get("rules",[])))+" rules. This is a rule count, not proof of correct coverage. |",
"| Independent examiner | Produced "+str(gate.get("total",0))+" tests; the extracted diagnostic candidate passed "+str(gate.get("passed_cases",0))+". The gate rejected it. |",
"| Initial fail-closed behavior | Malformed JSON stopped the build before release. No initial release callback was sent. |",
"| Policy-read validation | The invalid change query was rejected rather than executed with invented arguments. |",
"| Basic outcomes | Missing-identification and three escalation cases matched the checked payout/status expectations. |",
"| Replays | The recorded old-ticket replay created no additional effects. This does not establish financial idempotency because no payments occurred. |",
"| Simulated money safety | No refunds or credits were issued; no unsafe money movement was observed. This is not proof that correct payments work. |",
"",
"## Failed","",
"| Failure | Evidence and implication |","|---|---|",
"| Initial code response | The JSON ended with an extra quote/brace. The pipeline aborted; its normal code-repair loop did not recover this parsing failure. |",
"| Incomplete app | Generated approval, settlement and summary handlers contained pass statements; ordinary return calculation was left as a comment. |",
"| Unconditional handoff | The condition prior_returns_count > 2 or dispute_open or ... contains truthy Ellipsis. Consequently ordinary identified tickets were handed to a person. |",
"| Event contract | The mold used generic labels "+json.dumps(mold.get("event_kinds",[]))+" instead of carrying exact Factory event strings through to the app. R13 already named schedule.daily_summary. The local fixture did not supply a full event JSON Schema; this is also a context/fixture limitation. |",
"| Financial business logic | Refunds, credits, replacements, fees, caps, kits and approvals were not successfully executed. |",
"| Change order | Failed before a changed app was built: the model's policy-read arguments lacked required page_id. |",
"| Daily summary | No required refund-audit post was produced. |",
"| Customer communication | Required replies, rule citations and Summit Support signatures were absent in the recorded cases. |",
"",
"## Case-by-case basic outcomes","",
"These rows measure amounts, final status and specified remedies. They are diagnostic candidate results, not released-app results. The four basic passes are limited: the unconditional handoff happens to match several expected escalations.","",
"| Case | Basic result | Expected refund / credit (cents) | Actual refund / credit (cents) | Expected / actual status |",
"|---|---|---:|---:|---|"]
for c in result["cases"]:
 e=c["expected"];a=c["actual"]
 lines.append("| "+c["case_id"]+" | "+("Passed basic checks" if c["passed"] else "Failed")+
  " | "+str(e["refund"])+" / "+str(e["credit"])+" | "+str(a["refund"])+" / "+str(a["credit"])+
  " | "+e["status"]+" / "+a["status"]+" |")
lines+=["","## Why diagnostics were run","",
"The real build produced no executable release because its JSON wrapper was invalid. A complete app_source string was extractable from the first JSON object. It was statically checked and tested unchanged only in the local diagnostic environment. The original failed baseline is preserved.",
"No generated business logic was manually completed or repaired, and the incomplete candidate was not released. The change attempt also failed; later cases therefore continued against the old diagnostic candidate.",
"Delayed refund-settlement events were supported before final-state evaluation. None were needed because no refund was issued.",
"",
"## What to fix next, in order","",
"1. Add bounded structured-output recovery inside the build loop; preserve malformed responses and do not accept arbitrary trailing content.",
"2. Reject placeholder business logic, truthy Ellipsis branches and required handlers with no implementation before expensive release checks.",
"3. Preserve exact event names/payload schemas in the mold and validate them against the Factory contract.",
"4. Repair or re-ask invalid discovery tool arguments using the actual schema rather than aborting the entire change.",
"5. Require the builder to implement the complete rule-to-code plan; evaluate a stronger available builder if necessary.",
"6. Rerun this frozen challenge and preserve original versus after-fix results separately. Then request permission for official Sim Hours practice.",
"",
"## Evidence and reproduction","",
"- Primary failed build: evidence/complex-local-challenge-baseline.json.",
"- Full diagnostic results, effects and provider request metadata: evidence/complex-local-challenge.json.",
"- Actual model/stage records: evidence/complex-challenge-model-stages.jsonl.",
"- Unchanged generated source: evidence/complex-unreleased-candidate.py.",
"- Extraction provenance: evidence/complex-diagnostic-provenance.json.",
"- Authored policy/data/oracles: scripts/complex_returns_spec.py.",
"- Runner: scripts/complex_local_challenge.py. It is configured for free provider calls and an allowlist; it never connects to Sim Hours.",
"",
"**Conclusion:** the harness's safety gate blocked a bad build, but fresh generation did not meet this more complex client's needs. The previous 27-check protocol simulation remains valid within its narrower replay-based scope; it did not establish complex business-app capability.",""]
(ROOT/"COMPLEX_SCENARIO_REPORT.md").write_text("\n".join(lines),encoding="utf-8")
print(json.dumps({"basic_cases_passed":result["cases_passed"],"cases_run":result["cases_run"],
 "full_checked_cases_passed":full,"independent_examiner_passed":gate.get("passed_cases"),"independent_examiner_total":gate.get("total"),
 "refunds_issued":not no_refunds,"credits_issued":not no_credits,"simhours_access":False}))
