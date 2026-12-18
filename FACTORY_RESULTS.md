# Factory engineering results (provisional)

This file reports local engineering checks separately from Sim Hours assignment scores. No Friday result is claimed.
Model charges below use configured free-endpoint rates, not a provider invoice. Development-assistant cost and local hosting cost are not measured.
Parent-stage elapsed times include nested model calls; do not add them to model times as total wall time.

| Run | Recorded model calls | Reported input tokens | Reported output tokens | Configured model cost USD |
|---|---:|---:|---:|---:|
| local-model-smoke-1797542852 | 2 | 89 | 347 | 0.000000 |
| synthetic-build-1797543141 | 4 | 7422 | 21807 | 0.000000 |
| synthetic-build-1797543383 | 5 | 8025 | 5835 | 0.000000 |
| synthetic-build-1797543640 | 6 | 8303 | 4815 | 0.000000 |
| synthetic-build-1797543839 | 4 | 2297 | 1435 | not fully known |
| synthetic-build-1797544023 | 4 | 4177 | 3880 | 0.000000 |
| synthetic-build-1797576683 | 1 | 447 | 88 | 0.000000 |
| synthetic-build-1797576707 | 27 | 53244 | 29043 | 0.000000 |

Token totals include only fields actually returned. Earlier probe cache/reasoning counts were over-redacted; they remain unavailable, not reconstructed.
Failed generations and attempts remain included.

## Full build smoke attempts

- synthetic-build-1797543141: failed; Model response could not be decoded; JSONDecodeError. Scope: synthetic client only.
- synthetic-build-1797543383: failed; independent_gate_failed_after_repair_budget. Scope: synthetic client only.
- synthetic-build-1797543640: failed; independent_gate_failed_after_repair_budget. Scope: synthetic client only.
- synthetic-build-1797543839: failed; Provider HTTP 503; inspect provider dashboard, not secret-bearing raw output. Scope: synthetic client only.
- synthetic-build-1797576683: failed; discovery_probe_not_read_only. Scope: synthetic client only.
- synthetic-build-1797576707: passed; commit 779b25df7b5d98b51742f98a87f77609ad4114ce. Scope: synthetic client only.

## Routing

Builder: NVIDIA Nemotron Lightning; examiner: Gemini Flash-Lite. These are configured role choices, not evidence that either is generally superior.
NVIDIA thinking was disabled after an earlier synthetic build failed JSON decoding. See ledger and failure records; later independent-gate failures are also preserved.
No Friday routing-change effect, accepted-change cost or real-client delivery cost has been measured yet.

## Reproduction

Run python scripts/report_factory.py. Sources: ledger/factory-stages.jsonl and evidence/factory-build-smoke.jsonl.


## Local generated changes

- synthetic-change-1797576944: failed; independent_gate_failed_after_repair_budget. Synthetic only.
- synthetic-change-1797577180: failed; Model response could not be decoded; JSONDecodeError. Synthetic only.
- synthetic-change-1797577431: failed; independent_gate_failed_after_repair_budget. Synthetic only.
- synthetic-change-1797577615: passed; commit ed2f1855204e306326286cb413d446f19e5ea5ce. Synthetic only.

## Financial gate fixture

- Passed: four synthetic boundary/approval/cap cases, with planted mutation evidence. This fixture was hand-authored; it is not a generated Friday app.