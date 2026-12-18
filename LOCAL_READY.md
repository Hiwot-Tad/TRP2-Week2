> IMPORTANT NEW RESULT: The later complex fresh-generation test failed. Read COMPLEX_SCENARIO_REPORT.md before relying on the earlier local-readiness statement below.

# Local factory checkpoint

The local reusable factory has completed an invented-client build and an independently checked change. This is engineering evidence, not a Friday assignment result.

## Verified local results

- 104 unit/regression tests passed on this checkpoint's implementation.
- A two-model build passed: NVIDIA Nemotron Lightning generated the app and Gemini Flash-Lite generated independent checks.
- Synthetic initial release: 1.0.0, commit 779b25df7b5d98b51742f98a87f77609ad4114ce; 133,593 ms in that rehearsal.
- Synthetic change: 1.1.0, commit ed2f1855204e306326286cb413d446f19e5ea5ce; 121,016 ms in that rehearsal.
- During the change, the old version handled a request with its old rule. The new version handled new work with the changed rule. An old ticket replay produced no repeated action.
- The independent no-op mutant was rejected. Separate hand-authored financial gate fixtures passed four boundary/approval/cap cases and caught approval-bypass and cap-removal mutants. These financial fixtures are not generated client apps.
- Local isolation/state/duplicate-effect smoke passed.
- The latest credential audit scanned 112 public files and found no saved-credential matches. New report files added afterward contain no credential values; rerun the audit before publication.

Read the actual evidence in factory-build-smoke.jsonl, factory-change-smoke.jsonl, factory-financial-smoke.jsonl and factory-isolation-smoke.jsonl under evidence/.

## Corrections made while testing

Unsafe discovery suggestions are refused and logged. Exact SDK/event formats are specified to the builder, and invented SDK methods fail a static gate. Model JSON decoding permits only one complete object with a narrowly recognised trailing quote or Markdown wrapper; raw responses are preserved privately. Extra objects/instructions are rejected.

The examiner runner handles status lists covering one cycle or all repeated invocations, and exact-once tool-name shorthand. It validates repeat limits, infers financial cases rather than trusting a model's label, and supports per-event assertions to catch premature payments. Earlier failures are preserved.

App execution and queue waiting now respect the original delivery deadline, with cleanup/reply margin. The default execution cap is 45 seconds. No real-client burst-latency guarantee is claimed.

## Permission and remaining work

No Sim Hours access occurred during the latest local continuation. Do not start a Relay connection, health/contract check, practice run, read account/run data or submit anything without the user's explicit permission.

The separate factory-contract-check practice scenario is still pending. The old nine-rule Check contract passed before these latest local changes; it is not a substitute for another authorized verification.

Additional GitHub product repository/issue creation is implemented but disabled pending authorization. The main harness repository is private; confirm grader access before final publication.

Friday's actual requirements, product, shift, debrief and final selection are not done. The tutor removed the sandbox submission; the app runs locally through Relay. Local containers provide code isolation only.

Known limitations include fixture/model fallibility, crash/release-notification recovery, pending approvals across arbitrary changes, unknown-client interpretation, per-product serialization and model quota/provider availability. See docs/SATURDAY_KNOWN_GAPS.md.

No worker is running at this checkpoint. Local source/evidence are saved; the new engineering checkpoint has not been pushed to GitHub.
