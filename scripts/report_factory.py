"""Generate provisional factory evidence summary; never mix local smoke with graded runs."""
import json,sys
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
def rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []
stages=rows(root/"ledger/factory-stages.jsonl")
groups=defaultdict(list)
for row in stages:groups[row["run_id"]].append(row)
lines=["# Factory engineering results (provisional)","",
"This file reports local engineering checks separately from Sim Hours assignment scores. No Friday result is claimed.",
"Model charges below use configured free-endpoint rates, not a provider invoice. Development-assistant cost and local hosting cost are not measured.",
"Parent-stage elapsed times include nested model calls; do not add them to model times as total wall time.","",
"| Run | Recorded model calls | Reported input tokens | Reported output tokens | Configured model cost USD |",
"|---|---:|---:|---:|---:|"]
for run,items in groups.items():
    calls=[r for r in items if r.get("model")]
    ins=[r.get("usage",{}).get("input_tokens") for r in calls]
    outs=[r.get("usage",{}).get("output_tokens") for r in calls]
    cost=[r.get("cost_usd") for r in calls]
    lines.append("| "+run+" | "+str(len(calls))+" | "+str(sum(x for x in ins if isinstance(x,int)))+
                 " | "+str(sum(x for x in outs if isinstance(x,int)))+" | "+
                 ("not fully known" if any(x is None for x in cost) else format(sum(cost),".6f"))+" |")
lines+=["","Token totals include only fields actually returned. Earlier probe cache/reasoning counts were over-redacted; they remain unavailable, not reconstructed.",
"Failed generations and attempts remain included.","","## Full build smoke attempts",""]
for row in rows(root/"evidence/factory-build-smoke.jsonl"):
    lines.append("- "+row["run_id"]+": "+("passed" if row["passed"] else "failed")+
                 ("; "+row.get("message","") if not row["passed"] else "; commit "+row["release"]["commit_sha"])+
                 ". Scope: synthetic client only.")
lines+=["","## Routing","",
"Builder: NVIDIA Nemotron Lightning; examiner: Gemini Flash-Lite. These are configured role choices, not evidence that either is generally superior.",
"NVIDIA thinking was disabled after an earlier synthetic build failed JSON decoding. See ledger and failure records; later independent-gate failures are also preserved.",
"No Friday routing-change effect, accepted-change cost or real-client delivery cost has been measured yet.",
"","## Reproduction","",
"Run python scripts/report_factory.py. Sources: ledger/factory-stages.jsonl and evidence/factory-build-smoke.jsonl.",""]
lines += ["", "## Local generated changes", ""]
for row in rows(root/"evidence/factory-change-smoke.jsonl"):
    lines.append("- "+row["order_id"]+": "+("passed" if row["passed"] else "failed")+
                 ("; commit "+row["commit_sha"] if row["passed"] else "; "+row.get("message",""))+". Synthetic only.")
lines += ["", "## Financial gate fixture", ""]
for row in rows(root/"evidence/factory-financial-smoke.jsonl"):
    lines.append("- "+("Passed" if row["passed"] else "Failed")+": four synthetic boundary/approval/cap cases, with planted mutation evidence. This fixture was hand-authored; it is not a generated Friday app.")
(root/"FACTORY_RESULTS.md").write_text("\n".join(lines),encoding="utf-8")
print("Updated FACTORY_RESULTS.md from",len(stages),"real ledger entries")
