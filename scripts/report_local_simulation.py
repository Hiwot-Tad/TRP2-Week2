"""Render the actual offline simulator result without inventing a grade."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
r=json.loads((root/"evidence/local-platform-simulator.json").read_text(encoding="utf-8"))
lines=["# Offline Sim Hours-style test report","",
"**Result: "+str(r["passed_checks"])+"/"+str(r["total_checks"])+" local checks passed.**",
"This is an in-process platform emulator, not an official Sim Hours grade or contract result.","",
"## What ran","",
"The simulator drove the actual Factory/Relay polling, acknowledgement, dispatch, durable reply, build/gate, version-routing and webhook code.",
"It supplied local stateful service doubles and replayed previously generated office-app/model outputs. It did not ask fresh models to build an unfamiliar app.",
"The financial workflow was a labelled hand-authored fixture, separate from the generated office app.","",
"## Results","",
"| Local check | Result |","|---|---|"]
for c in r["checks"]:
 lines.append("| "+c["check"].replace("_"," ")+" | "+("Passed" if c["passed"] else "Failed")+" |")
lines += ["","## Network and credentials","",
"Observed Python HTTP request attempts: **"+str(r["network_attempts"])+"**. Requests were guarded against accidental network access.",
"No Sim Hours endpoint, account, scenario, run or submission was accessed. No provider calls or API credentials were needed.",
"Generated candidate processes used the existing local isolated runtime; this is not a sandbox submission.","",
"## Reproduce","",
"With dependencies installed and the local runtime image built, run:",
"",
"    python -B scripts/local_platform_simulator.py",
"    python -B scripts/report_local_simulation.py",
"",
"Open regression fixtures are in tests/fixtures/offline_platform. They are synthetic test data, not Friday hidden checks.",
"Result data, observed effects and release callbacks are in evidence/local-platform-simulator.json. Detailed working artifacts stay in the ignored local path recorded there.","",
"## What remains unproven","",
"- Real MCP/Relay authentication, network behavior and server-side deadlines.",
"- Actual provider quota/availability and fresh build quality on an unfamiliar request.",
"- Friday's real rules, tools, outcomes and traffic volume.",
"- General crash recovery, arbitrary reordered events and broader concurrent load.",
"- A product repository publication tied to a successful Larkspur release; the synthetic publishing path was separately verified.",
"",
"The recorded Larkspur attempt failed before release. Any new Sim Hours run or check requires the user's explicit direction.",""]
(root/"LOCAL_SIMULATION_REPORT.md").write_text("\n".join(lines),encoding="utf-8")
print("Saved LOCAL_SIMULATION_REPORT.md from actual result data")
