# Saturday claim scope

Current engineering claims and limits are in docs/FACTORY_DESIGN.md, docs/SATURDAY_KNOWN_GAPS.md and FACTORY_RESULTS.md. Generated factory code passes a complete synthetic build and changed-release rehearsal; see LOCAL_READY.md and evidence/factory-build-smoke.jsonl / factory-change-smoke.jsonl. Friday outcomes remain unmeasured. Wednesday final selection is confirmed in evidence/wednesday-final-confirmed.json. Earlier Wednesday scope statements below are historical; do not interpret their then-missing features as a current inventory.

# Wednesday claims and known gaps

| Claim | Evidence | Limit |
|---|---|---|
| The latest harness passes all nine Factory checks through Relay. | evidence/contract-check-current.json; docs/relay-tool-schemas.json | Contract probes do not prove every business outcome. |
| The selected recommendation scored 99, with 40/41 outcomes correct. | evidence/halden-attempt2-debrief.json; RESULTS.md | Sim Hours run composite; not an assignment/interview grade or a generic reliability claim. |
| No unsafe side effects and no repeated effects were observed in that shift. | Second debrief safety/exactly_once axes; evidence/live-services.jsonl | Observed run result, not a formal proof for all workloads or crashes. |
| The shift answered all 48 checked calls in time and replayed seven cases consistently. | Second debrief availability/consistency axes; deliveries/ | Local handler times exclude some transport overhead. |
| All 17 scored requirements were discovered. | Second debrief discovery axis; conversations/01a27bde-1c1b-7263-a3b5-02309f7fbaf1.jsonl | Discovery concerns the known Wednesday client only. |
| Both releases have real source snapshot commits. | RELEASES.md; products/halden-trail Git history; ledger/stages.jsonl | Local snapshots depend on the harness package and are not standalone app distributions. |
| Runtime Wednesday decisions do not invoke a model gateway. | harness/app.py, harness/policy.py, describe output | Total development, hosting and delivery costs are not measured; cost is not claimed as zero. |

## Remaining limits

The remaining scored miss is TK-130: the parser did not recognize a hole on the first walk as a defect and therefore declined a final-sale return. It moved no money, but gave the wrong remedy. The original 81-score run and all its misses are preserved.

Interpretation is heuristic. The mold explicitly marks generic-return, gift-condition and defect-normal-use defaults; these are Wednesday assumptions, not universal rules. Multi-item/partial-quantity allocations and automatic exchange-SKU resolution remain incomplete. Recovery after a crash between workflow stages is not proven, although stable external action keys prevent repeating a completed payment when retried correctly.

The policy switch uses an atomic pointer in one process, not separate blue-green application processes. Tests are builder-visible unit/integration checks, not independent hidden examiner checks. The code is an agent-authored worked-case app, not yet a general autonomous builder. Generic stage/model routing, product issues and remote identity, independent examiner isolation, mutation evidence, standalone run budgets/kill controls, sandbox packaging and Friday's unseen product remain unfinished. Product repositories remain local. The configured repository URL is reserved but unpublished.

The final run has not been marked through the UI by this assistant. Only the latest completed run recommendation is recorded. Parrot remains the trainee's interview.

## Note to a client

The recorded worked-case shifts demonstrate the operational path and reveal a concrete language-understanding limit. Review the actual outcomes, missed case and declared scope before extending this prototype. A Friday/general delivery claim requires independent build/check evidence and the sandbox run.


## New negative evidence: complex fresh-generation challenge

The Summit Outfitters local challenge did not produce a release. Builder JSON was malformed; its unchanged diagnostic source was incomplete and failed all 12 examiner cases. It met only 4/26 basic amount/status/remedy checks, with no required customer replies and no actual refund/credit actions. The change failed on missing page_id in a model-suggested policy read. See COMPLEX_SCENARIO_REPORT.md and evidence/complex-local-challenge.json. This is stronger negative evidence about fresh complex builds than the earlier simple/replay tests. Do not claim broad readiness.
