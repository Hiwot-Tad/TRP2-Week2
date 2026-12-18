> Latest evidence: the complex fresh-generation challenge failed. Read COMPLEX_SCENARIO_REPORT.md; the earlier replay-based 27-check simulation does not prove complex app-building capability.

# Saturday reusable factory

See SATURDAY.md for the new worker, docs/FACTORY_DESIGN.md for architecture, FACTORY_RESULTS.md for measured engineering checks and docs/SATURDAY_KNOWN_GAPS.md for unfinished verification. The tutor has removed the sandbox submission; the endpoint uses Relay.

Wednesday final selection is now confirmed by Sim Hours in evidence/wednesday-final-confirmed.json. Historical notes below describe the earlier checkpoint.

# TRP2 Week 2: Verified Delivery Harness

Wednesday implementation for the Halden Trail worked scenario. The project connects outward over Sim Hours Relay; no public URL is required. The Factory health check and all nine contract checks passed. Two Halden Trail runs closed with Sim Hours composites 81 and 99. The recommended 99 run has 40/41 outcomes correct, no unsafe effects and all 48 checks answered in time. It still needs UI selection and the Parrot interview. See WEDNESDAY.md.

## Run

Use Python 3.12 with requests and tzdata. Credentials are stored outside the repository.

```powershell
python -m harness.relay C:/Users/Hp/.config/trp2/week2-relay-registration.json
python scripts/status.py
python -B -m unittest discover -s tests
```

The worker caches duplicate messages and delivery results, uses stable service action keys, handles approval/settlement webhooks and ships the scheduled policy change through an atomic version pointer. Local state is under ignored .state/. Product snapshots have their own local Git repository under products/halden-trail.

## Evidence and limits

See WEDNESDAY.md, DESIGN.md, conversations/, deliveries/, evidence/ and ledger/. Product commits and release notifications are logged. Wednesday is not yet the final autonomous builder: there is no independent hidden examiner, generic Friday build loop, remote product issue creation or sandbox package. A separate Docker/network isolation design is still needed for the final.

Original source: harness/, scripts/ and tests/, authored with a coding assistant. Upstream Python, requests and the Sim Hours MCP/Relay protocol supply runtime and transport functionality. No reference project source was copied. Model providers are not called by Wednesday delivery decisions. Development-assistant usage is outside the runtime ledger and is not claimed as zero cost.
