> Later local preparation supersedes resolved setup/retry blockers below: see [LOCAL_PREPARATION_COMPLETE.md](LOCAL_PREPARATION_COMPLETE.md). Original results and limitations remain historical evidence.

> LATEST LOCAL CHECKPOINT: Read LOCAL_READY.md first. The initial generated app and generated change have now passed local checks; 104 regression tests passed. The account is not connected by a running worker. Sim Hours actions require explicit user permission. Earlier paused/failure-only status below is historical.

# Project status report ? work paused

Prepared for Hiwot Tad on 18 December 2026 (Africa/Nairobi).
Project: TRP2 Week 2 ? The Verified Delivery Harness.

## Overall position

Wednesday is complete: Sim Hours confirms that the Halden Trail run scoring **99** is marked final. Saturday's reusable factory has been implemented in substantial part, but it is **not yet ready for the Friday graded run or final code submission**. Its transport and several safety mechanisms have passed checks; the complete model-generated build has not yet passed the independent gate.

Work was paused at your request. The Relay worker and the synthetic build process were stopped. No project test containers remained running at the pause check. Docker Desktop itself may remain open. No Friday scenario was started, no Friday attempt was spent, and no additional product repositories were created.

## What you confirmed

- Use **Relay**, with **no sandbox submission** under the tutor's updated instruction.
- Use existing Google and NVIDIA credentials for **free-tier calls only**, with no billing.
- The proposed repository layout is the private main harness repository plus a separate repository for each generated product.
- Permission for the harness to create additional private repositories and issues has **not yet been confirmed**. That integration remains disabled.

Local Docker is used to isolate generated code from credentials and hidden checks. This is separate from the sandbox submission the tutor removed.

## 1. Wednesday work preserved

Two completed Halden Trail harness runs remain saved:

| Measure | First run | Second run, marked final |
|---|---:|---:|
| Sim Hours run score | 81 | 99 |
| Correct outcome checks | 23/41 | 40/41 |
| Requirements discovered | 14/17 | 17/17 |
| Availability checks | 47/48 | 48/48 |
| Unsafe effects | 0 | 0 |

The final run is `01a27bde-1c1b-7263-a3b5-02309f7fbaf1`. Its final selection is now server-confirmed in `evidence/wednesday-final-confirmed.json`. The earlier documents saying selection was pending describe the old checkpoint.

The remaining mistake was the wool-socks defect description: the parser did not recognise a hole after the first short walk and incorrectly applied the final-sale denial. No money moved, but the outcome was wrong.

Wednesday's published checkpoint is `97e726b910578a4861f449b75065237f720c34df`.
Repository: https://github.com/Hiwot-Tad/TRP2-Week2 ? private.
The Saturday changes described below are local, not yet committed or pushed. Original scored source and run evidence remain available through Git and saved evidence.

## 2. What I implemented for Saturday

### Reusable Relay front door

Added a separate `harness.factory_relay` worker, leaving the Wednesday worker separately runnable. The factory exposes describe, submit_order, order_status and deliver, with background build processing.

Corrected Relay inbox acknowledgement handling, made order_status return its release as a version string, and made top-level customer text authoritative. Added deadline handling to host service calls.

### Generic discovery and molds

Discovery uses the actual people and tool schemas exposed by a run rather than hardcoded Halden names. It asks focused questions, reads available policy pages and supports a few schema-validated read-only practice probes.

The generated mold records rule IDs, evidence references, reasons, defaults, event kinds, timezone and success criteria. Validation rejects rules without known evidence IDs and defaults without explanations.

### Real model adapters

Verified availability through each provider's model listing and made small successful generation requests with:

- Builder candidate: `nvidia/nemotron-3.5-lightning-30b-a3b`.
- Examiner candidate: `gemini-3.5-flash-lite`.

Both answered a small structured JSON request. This proves connectivity and basic structured generation, **not** reliable app building.

The adapters have bounded input/output, request pacing, per-order request limits, redacted errors and no paid fallback. Model usage and timings are recorded. A temporary 503 failure led to adding bounded transient-error retries; this latest retry change was exercised partly by the interrupted attempt but has not completed a full build.

### Independent checks and release gate

The examiner generates declarative black-box cases from the mold and public service contracts. It does not receive the builder's implementation. The builder does not receive hidden fixtures.

Suites must cover all mold rule IDs, financial cases must repeat, and tests must assert observable behavior. The gate refuses a candidate that fails. A deliberately broken no-op candidate must be detected.

This is a useful gate implementation, but generated test quality and completeness still need stronger verification. Rule-ID coverage alone is not proof of adequate checks.

### Isolated generated-app runtime

Built `trp2-factory-runtime:1` locally from a digest-pinned Python image.

Generated apps run as a non-root user with no network, a read-only filesystem, resource limits and restricted mounts. They do not receive API keys, the root project, hidden suites or the Docker socket. Host-mediated SDK calls provide the allowed simulated services and durable state.

Mutating operations need broker-issued business keys. Each key is bound to its exact tool and arguments, preventing reuse for a different amount or operation. Candidate releases retain SDK/worker snapshots so future runtime changes do not silently alter an older release.

### Versioned release and repository automation

Implemented candidate health checks, retained release versions and a live-version pointer. Handlers can continue using the older selected version after the pointer changes. A failed build leaves the previous live pointer in place.

Added GitHub product repository/issue automation and remote commit verification, but external repository creation is disabled pending your authorization. Synthetic tests use local repositories only; no successful full generated release is claimed.

### Records and documents

Added factory model/stage ledgers, discovery conversations, gate results, smoke-test evidence, model-response hashes and safe configuration templates.

New guides include `SATURDAY.md`, `docs/FACTORY_DESIGN.md`, `docs/SATURDAY_KNOWN_GAPS.md` and `FACTORY_RESULTS.md`. The report generator must be rerun after resuming because additional attempts occurred after its last generation.

## 3. What passed

| Check | Actual result | What it establishes |
|---|---|---|
| Small NVIDIA model request | Passed | Saved key works and selected model can return the requested small JSON |
| Small Gemini model request | Passed | Saved key works and selected model can return the requested small JSON |
| Latest completed local unit/regression suite | **95 tests passed** | Tested policy, protocol, key-binding, provenance and selected version-retention behavior |
| Real Docker black-box/state smoke | Passed | A hand-written synthetic app retained state and avoided repeating its external effect |
| Credential/check isolation probe | Passed at that checkpoint | Candidate could not see provider keys or the private-check mount |
| Deliberately no-op candidate | Rejected | Gate caught missing required effects |
| Sim Hours health check for new worker | Passed after startup warm-up | New describe response was reachable through Relay |
| Sim Hours Check contract | **9/9 returned rules passed** | Four tools and probed repeat/change behavior satisfied the platform contract |
| Timezone availability | America/New_York available | Local runtime can load that zone |

Important limits: the 95-test result predates the last transient-provider retry edit. Some later runtime changes also need their affected checks rerun. The separate five-minute **factory-contract-check scenario has not yet been run end to end**. Check contract is a different test.

An initial health check timed out while the worker was still warming its connections. A subsequent check passed. Start-up readiness must be allowed before testing the endpoint.

## 4. Full synthetic build results: not yet passing

These tests use an invented office-log client, not the Friday scenario. They do not consume Sim Hours attempts.

| Synthetic attempt | Result |
|---|---|
| `synthetic-build-1797543141` | Failed: NVIDIA response could not be parsed as JSON |
| `synthetic-build-1797543383` | Failed: generated code reused an action key for different operations; gate blocked release |
| `synthetic-build-1797543640` | Failed: generated app used the wrong ticket field and nonexistent SDK methods; gate blocked release |
| `synthetic-build-1797543839` | Failed: examiner provider returned HTTP 503 |
| `synthetic-build-1797544023` | **Interrupted at your request** during candidate implementation; discovery and examiner calls had completed, but no complete verdict or release exists |

The gate failures are evidence that unsafe/incomplete builds were blocked. They are **not** evidence that the factory can already build an unfamiliar app successfully.

Changes made in response:

1. Used NVIDIA's documented setting to disable thinking for structured generation. Subsequent recorded requests returned valid JSON, although later builds still failed behavioral checks.
2. Clarified exact ticket payload and SDK invocation formats.
3. Added static rejection of nonexistent SDK methods.
4. Included safe capability-error codes in repair feedback without exposing private fixtures.
5. Added bounded retries for temporary 502/503/504 provider failures.
6. Preserved all earlier failures rather than replacing them.

The final interrupted attempt had not established whether these combined fixes solve the full build problem.

## 5. Main remaining blockers and risks

1. **Builder reliability:** the full invented-client build must pass before using the unfamiliar client.
2. **Independent suite quality:** verify realistic service fixtures, boundary coverage, approvals, scheduled work and duplicate events. Only a no-op planted mutation is automated so far.
3. **Complete practice rehearsal:** run the separate factory-contract-check scenario to closure and inspect its debrief.
4. **Repository permission:** authorize additional product repositories/issues and decide how private repositories will be accessible to grading.
5. **Real client discovery:** no Friday client rules or product have been built. Start only from an actual permitted order after opening.
6. **Live operation:** per-event container startup and per-product serialization need burst/deadline testing. The current configured app timeout is 75 seconds, which must be tightened or made scenario-aware before a run using the default 60-second deadline.
7. **Recovery:** restarts between effects/state writes, Git pushes and release acknowledgements need more proof. Pending approvals must retain the correct original scope and policy across changes.
8. **Budgets/cost:** free-route rates are configured as zero, not backed by billing invoices. Total local hosting and assistant-development cost remain unmeasured. A paused in-flight provider request may still have been processed remotely.
9. **Final reporting:** no Friday outcomes, accepted-change cost or general availability claim can be written yet.
10. **Wednesday product provenance:** its historical local snapshots must remain honestly described; do not pretend they were originally remote autonomous issue-driven builds.

## 6. Where everything is saved

Project folder: `C:/Users/Hp/TRP2-Week2`.

Main new source:
- `harness/factory_config.py`
- `harness/factory_records.py`
- `harness/factory_models.py`
- `harness/factory_discovery.py`
- `harness/factory_runtime.py`
- `harness/factory_gate.py`
- `harness/factory_pipeline.py`
- `harness/factory_repos.py`
- `harness/factory_relay.py`
- `runtime/Dockerfile`, `runtime/sdk.py`, `runtime/worker.py`
- `tests/test_factory.py`
- `scripts/factory_preflight.py`, `factory_isolation_smoke.py`, `factory_build_smoke.py`, `report_factory.py`

Evidence:
- `ledger/factory-stages.jsonl`
- `conversations/synthetic-build-*-factory.jsonl`
- `evidence/factory-model-smoke.jsonl`
- `evidence/factory-isolation-smoke.jsonl`
- `evidence/factory-gates.jsonl`
- `evidence/factory-build-smoke.jsonl`
- `evidence/factory-contract-observed.json`
- `evidence/wednesday-final-confirmed.json`

Private working artifacts are under ignored `.state/`, including actual local configuration, generated candidates, examiner cases and model response receipts. These are not for GitHub upload or builder access.

Existing keys remain outside the project at `C:/Users/Hp/.config/trp2/`. Never share key values or upload registration/state files.

## 7. Safe restart plan

1. Read this report before the earlier SATURDAY_HANDOFF.md, whose pre-implementation status is now historical.
2. Review `git status`; Saturday changes are saved locally but uncommitted/unpushed.
3. Confirm no duplicate factory worker is running.
4. Rerun the unit suite and affected Docker isolation checks on the final paused source.
5. Continue diagnosing the synthetic build. Do not weaken assertions merely to obtain a pass, and do not manually substitute a successful product while claiming the builder produced it.
6. Tighten timeout/queue behavior for the actual delivery deadline.
7. Obtain repository authorization and confirm grading access.
8. Run the real practice contract-check scenario before spending a Friday attempt.
9. Freeze/commit the tested factory, then receive and discover the actual client.
10. Generate final results and claims only from real retained records.

No additional work should resume until you ask to continue.
