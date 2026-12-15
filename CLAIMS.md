# Wednesday claims and known gaps

| Claim | Evidence | Limit |
|---|---|---|
| Relay registration and all nine Factory checks passed. | evidence/contract-check-passed.json; docs/relay-tool-schemas.json | Contract probes do not prove refund correctness. |
| The policy and execution tests passed before release. | evidence/relay-events.jsonl, gate events; tests/ | Builder-visible tests; not an independent examiner. |
| The app can await approval and finish through a webhook. | evidence/live-services.jsonl; evidence/relay-events.jsonl | Full outcome score is pending. |
| The policy change was released with an actual snapshot commit. | evidence/relay-events.jsonl, release events; products/halden-trail Git history | Single-process pointer switch, not separate blue-green runtimes. |

Known gaps: deterministic language interpretation has observed false-unknowns; original condition can be missed; outer merge metadata requires correction; initial source does not fully handle partial-quantity returns or automatic exchange-SKU resolution. Runtime model calls are absent; development coding-assistant costs are not in this ledger. Product repositories are local and issues/remote identity are not yet implemented. The autonomous Friday build loop, independent inaccessible checks, planted-bug evidence, generic client discovery and sandbox submission remain future work.

A client should inspect the actual Sim Hours debrief, safety and duplicate outcomes before relying on this app. No deployment-readiness claim follows from unit tests alone.
