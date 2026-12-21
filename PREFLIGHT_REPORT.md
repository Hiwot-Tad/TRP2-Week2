> Later local preparation supersedes resolved setup/retry blockers below: see [LOCAL_PREPARATION_COMPLETE.md](LOCAL_PREPARATION_COMPLETE.md). Original results and limitations remain historical evidence.

# Offline preflight ? 19 December 2026

## Decision: do not start the graded run yet

The local regression tests pass, but the full offline simulator exposed a duplicate-message reply race. Paid building and required GitHub publishing are also disabled. No Sim Hours action, authenticated provider call or external GitHub action was performed. No application/harness source or credential file was changed during this preflight; only fresh test artifacts and this report were created. Original evidence was preserved.

## Checks actually executed

| Check | Current result | Evidence and scope |
|---|---|---|
| Full regression suite | 153 tests passed | evidence/preflight-regressions-20261219T094341Z.json; offline unit/regression tests. |
| Docker engine | Running, version 28.3.3 | Local docker info returned successfully. |
| Runtime image | Present | trp2-factory-runtime:1, sha256:38e38634bcb98acacc3895c04bece1890a70ea41f864e2e246408b6483e6b20b. |
| Four departments interviewed | Passed | evidence/preflight-contract-routing-20261219T094912Z.json; mocked discovery with four synthetic departments, not actual client answers. |
| Exact packing-report forwarding and request replay | Passed | Same routing evidence; exact schedule.packing_report and payload preserved, same request invokes the mock app once. Does not test packing arithmetic or kitchen side effects. |
| Approval/settlement forwarding and envelope replay | Passed | Same routing evidence; actual business decisions and refund reconciliation not tested by that routing check. |
| Runtime isolation/state/examiner gate | 3/3 checks passed | evidence/preflight-20261219T094451Z-factory_isolation_smoke.log. Real local isolated runtime; no remote services. |
| Financial gate fixture | 4/4 cases passed; 2/2 planted bugs caught | evidence/preflight-20261219T094451Z-factory_financial_smoke.log. Synthetic, hand-authored fixture. Checks exact approval limit, approval before payment, rejected approval, remaining cap; catches bypass and cap-removal bugs. |
| End-to-end platform emulator | Failed after 7 completed passing checks | evidence/preflight-20261219T094451Z-platform.json. Initial synthetic discovery/build/gate/commit/release/first delivery worked, but immediate same-message replay received no new reply. Remaining flow checks were not completed in this run. |
| Deterministic retry-race reproduction | Defect reproduced | evidence/preflight-retry-race-20261219T095101Z.json. Cached reply existed, but active-message filtering prevented scheduling a reply worker. |
| Credential presence | Required files/fields present | Builder/examiner keys, dedicated GitHub token and Relay registration file present. No secret values printed. This does not verify remote access or quota. |

The runtime harness summary, including durations and exact test log paths, is evidence/preflight-20261219T094451Z-runtime-summary.json.

## Newly confirmed defect

In harness/relay.py, Relay.run acknowledges each incoming item and skips it when its message_id is still in self.active. The worker saves its result and sends the response before clearing that active flag. A quick retry can therefore arrive after the result is saved but before cleanup, be acknowledged, and never get its cached result sent. The simulator timed out waiting for that response.

This was reproduced without Docker, network or services by setting the exact cached-result/active-worker boundary state and offering the same message ID again. No reply worker was submitted.

Smallest proposed fix: distinguish an in-progress message without a saved result from an active message with a completed saved result. The latter must schedule sending the existing response. Keep business-action and request caches intact; never repeat the business operation. Add a deterministic regression test and rerun the unchanged offline simulator. User approval for this source change is pending; no patch has been applied in this preflight.

## Current configuration blockers

1. paid_models.enabled is false; total_cap_usd is 0. The Qwen3 Coder Next primary and DeepSeek V3.2 backup are configured, but generation cannot proceed before an approved cap is enabled. No cap approval has been received.
2. publish_required is true while github.enabled is false. Publication is still configured for Hiwot-Tad. The dedicated Robseeeee token/owner file is present, but the repository adapter still uses the old generic Git credential flow. Even a good candidate would fail required remote publication. No new remote was created or modified.

Do not work around these blockers by disabling the examiner, weakening tests or presenting local-only commits as published releases.

## What this preflight cannot establish

- No fresh real-model build has been executed with the new OpenRouter builder pair.
- COMPLEX_SCENARIO_REPORT.md remains primary evidence of the earlier complex-generation failure: no release; all 12 examiner cases failed for the diagnostic source. The four basic outcome matches are not successful app evidence.
- The actual client's cutoffs, allergens, subscription rules, office rules, approval limits, exact service schemas and change policy have not been discovered or tested.
- Exact event routing passes do not establish correct subscription changes, packing reports, office invoices or monetary actions.
- Full current-code live-change/replay/burst behavior is not a pass: this emulator stopped early. Historical 27/27 evidence retains its earlier scope and must not replace today's failed result.
- Provider quota, GitHub token permissions, actual endpoint health/contract status and real delivery latency were not checked remotely.

## Safe next steps

First obtain approval for the local retry fix, test it, and rerun the preserved simulator. Configure the dedicated publishing identity with explicit external-action permission. Obtain a positive total OpenRouter cap and confirm provider-side credit limits before any paid calls. A separately authorized real-model rehearsal must demonstrate generation and independent examination. Only then request permission for Sim Hours checks or a graded run.
