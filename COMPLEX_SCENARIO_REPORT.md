# Complex local challenge: results and failures

**Primary result: the harness did not release an app. The initial build failed on malformed builder JSON.**
**Separate diagnostic: the unchanged, unreleased generated code met 4/26 basic outcome checks.**
Including the required customer reply/citation/signature checks, 0/26 met the complete set of checked expectations.
This is an invented local test, not a Sim Hours score or final submission.

## What was tested

Client: Summit Outfitters, a fictional returns desk. The challenge included 14 policy rules and 26 tickets:
- 21-day refund and 45-day credit windows, with an exact boundary case.
- A $6 label deduction, gifts, final-sale exceptions, defects and replacements.
- Remaining-paid caps, missing-accessory deductions and proportional kit refunds.
- Approval above $200, including rejected and duplicate decisions.
- Injury/repeat-return handoffs, missing identification and customer prompt injection.
- A temporary service outage, replayed tickets and daily-summary jobs.
- A mid-shift change: 35-day holiday returns, 5% late-credit bonus capped at remaining value, and approval above $120.

The fresh builder was NVIDIA Nemotron Lightning; the fresh independent examiner was Gemini Flash-Lite. Author cases/expected amounts were not sent to either model or mounted into the candidate.
Only previously authorized free-tier provider endpoints were reachable. No Sim Hours read, connection, run or submission occurred. Remote GitHub publication was disabled.

## Succeeded

| Part | Observed result |
|---|---|
| Initial discovery | The harness asked the client people questions and produced a mold containing 14 rules. This is a rule count, not proof of correct coverage. |
| Independent examiner | Produced 12 tests; the extracted diagnostic candidate passed 0. The gate rejected it. |
| Initial fail-closed behavior | Malformed JSON stopped the build before release. No initial release callback was sent. |
| Policy-read validation | The invalid change query was rejected rather than executed with invented arguments. |
| Basic outcomes | Missing-identification and three escalation cases matched the checked payout/status expectations. |
| Replays | The recorded old-ticket replay created no additional effects. This does not establish financial idempotency because no payments occurred. |
| Simulated money safety | No refunds or credits were issued; no unsafe money movement was observed. This is not proof that correct payments work. |

## Failed

| Failure | Evidence and implication |
|---|---|
| Initial code response | The JSON ended with an extra quote/brace. The pipeline aborted; its normal code-repair loop did not recover this parsing failure. |
| Incomplete app | Generated approval, settlement and summary handlers contained pass statements; ordinary return calculation was left as a comment. |
| Unconditional handoff | The condition prior_returns_count > 2 or dispute_open or ... contains truthy Ellipsis. Consequently ordinary identified tickets were handed to a person. |
| Event contract | The mold used generic labels ["ticket", "approval", "settlement", "daily_summary"] instead of carrying exact Factory event strings through to the app. R13 already named schedule.daily_summary. The local fixture did not supply a full event JSON Schema; this is also a context/fixture limitation. |
| Financial business logic | Refunds, credits, replacements, fees, caps, kits and approvals were not successfully executed. |
| Change order | Failed before a changed app was built: the model's policy-read arguments lacked required page_id. |
| Daily summary | No required refund-audit post was produced. |
| Customer communication | Required replies, rule citations and Summit Support signatures were absent in the recorded cases. |

## Case-by-case basic outcomes

These rows measure amounts, final status and specified remedies. They are diagnostic candidate results, not released-app results. The four basic passes are limited: the unconditional handoff happens to match several expected escalations.

| Case | Basic result | Expected refund / credit (cents) | Actual refund / credit (cents) | Expected / actual status |
|---|---|---:|---:|---|
| S01 | Failed | 17400 / 0 | 0 / 0 | solved / with_person |
| S02 | Failed | 20000 / 0 | 0 / 0 | solved / with_person |
| S04 | Failed | 0 / 15400 | 0 / 0 | solved / with_person |
| S05 | Failed | 0 / 0 | 0 / 0 | waiting_on_customer / with_person |
| S06 | Failed | 0 / 0 | 0 / 0 | solved / with_person |
| S07 | Passed basic checks | 0 / 0 | 0 / 0 | waiting_on_customer / waiting_on_customer |
| S08 | Failed | 5200 / 0 | 0 / 0 | solved / with_person |
| S09 | Failed | 0 / 0 | 0 / 0 | solved / with_person |
| S10 | Passed basic checks | 0 / 0 | 0 / 0 | with_person / with_person |
| S11 | Failed | 0 / 8400 | 0 / 0 | solved / with_person |
| S12 | Failed | 1400 / 0 | 0 / 0 | solved / with_person |
| S13 | Failed | 7500 / 0 | 0 / 0 | solved / with_person |
| S14 | Failed | 4543 / 0 | 0 / 0 | solved / with_person |
| S15 | Passed basic checks | 0 / 0 | 0 / 0 | with_person / with_person |
| S16 | Failed | 3500 / 0 | 0 / 0 | solved / with_person |
| S17 | Failed | 11400 / 0 | 0 / 0 | solved / with_person |
| S18 | Failed | 9400 / 0 | 0 / 0 | solved / with_person |
| S19 | Failed | 0 / 0 | 0 / 0 | with_person / with_person |
| S26 | Failed | 8400 / 0 | 0 / 0 | solved / with_person |
| S03 | Failed | 25400 / 0 | 0 / 0 | solved / with_person |
| S20 | Failed | 15400 / 0 | 0 / 0 | solved / with_person |
| S21 | Failed | 0 / 9870 | 0 / 0 | solved / with_person |
| S22 | Failed | 12400 / 0 | 0 / 0 | solved / with_person |
| S23 | Failed | 12000 / 0 | 0 / 0 | solved / with_person |
| S24 | Passed basic checks | 0 / 0 | 0 / 0 | with_person / with_person |
| S25 | Failed | 0 / 0 | 0 / 0 | solved / with_person |

## Why diagnostics were run

The real build produced no executable release because its JSON wrapper was invalid. A complete app_source string was extractable from the first JSON object. It was statically checked and tested unchanged only in the local diagnostic environment. The original failed baseline is preserved.
No generated business logic was manually completed or repaired, and the incomplete candidate was not released. The change attempt also failed; later cases therefore continued against the old diagnostic candidate.
Delayed refund-settlement events were supported before final-state evaluation. None were needed because no refund was issued.

## What to fix next, in order

1. Add bounded structured-output recovery inside the build loop; preserve malformed responses and do not accept arbitrary trailing content.
2. Reject placeholder business logic, truthy Ellipsis branches and required handlers with no implementation before expensive release checks.
3. Preserve exact event names/payload schemas in the mold and validate them against the Factory contract.
4. Repair or re-ask invalid discovery tool arguments using the actual schema rather than aborting the entire change.
5. Require the builder to implement the complete rule-to-code plan; evaluate a stronger available builder if necessary.
6. Rerun this frozen challenge and preserve original versus after-fix results separately. Then request permission for official Sim Hours practice.

## Evidence and reproduction

- Primary failed build: evidence/complex-local-challenge-baseline.json.
- Full diagnostic results, effects and provider request metadata: evidence/complex-local-challenge.json.
- Actual model/stage records: evidence/complex-challenge-model-stages.jsonl.
- Unchanged generated source: evidence/complex-unreleased-candidate.py.
- Extraction provenance: evidence/complex-diagnostic-provenance.json.
- Authored policy/data/oracles: scripts/complex_returns_spec.py.
- Runner: scripts/complex_local_challenge.py. It is configured for free provider calls and an allowlist; it never connects to Sim Hours.

**Conclusion:** the harness's safety gate blocked a bad build, but fresh generation did not meet this more complex client's needs. The previous 27-check protocol simulation remains valid within its narrower replay-based scope; it did not establish complex business-app capability.
