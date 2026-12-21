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


## Phase 1 reliability update ? 19 December 2026

| Claim | Evidence | Limit |
|---|---|---|
| Structured JSON/field failures receive one bounded correction opportunity before safe failure. | harness/factory_validation.py; harness/factory_models.py; tests/test_factory_validation.py; evidence/phase1-offline-tests.json | Mocked correction success; no fresh model-backed complex build rerun. Existing request/input budgets still apply. |
| Recognizable executable placeholders and empty handlers are blocked before examination. | harness/factory_pipeline.py; tests/test_factory_build_safety.py | Conservative static checks are not semantic correctness proof. |
| Failed candidates retain the old live version; serving releases with failed notifications are explicitly pending and can retry acknowledgement without rebuilding. | harness/factory_relay.py; tests/test_factory_build_safety.py | Mocked local tests, not a new live run; no persistent retry scheduler added. |
| The final local regression suite passes 136 tests (32 new). | evidence/phase1-offline-tests.json | Unit/regression results only; no Sim Hours, Docker or real model execution in this phase. |

See PHASE1_READINESS_REPORT.md for scope and limits. COMPLEX_SCENARIO_REPORT.md remains the primary actual complex-generation result: no release, and no after-fix complex outcome yet. New OpenRouter/GitHub credentials were not used. Historical Wednesday/early Saturday statements above retain their original context; the tutor's Relay/no-sandbox instruction governs current delivery.


## OpenRouter builder wiring ? 19 December 2026

Qwen3 Coder Next primary and DeepSeek V3.2 backup are now selected in the local reusable-factory configuration; Gemini remains the independent examiner. Paid calls are disabled pending approval of a total cap. Evidence: factory.openrouter.example.json, harness/factory_config.py, harness/factory_openrouter.py, tests/test_factory_openrouter.py and evidence/openrouter-builder-offline-tests.json (17 new tests; 153 total passed). See OPENROUTER_BUILDER_SETUP.md for limitations. No real OpenRouter request or complex-generation rerun was performed, and stronger build quality is not yet demonstrated. Old NVIDIA/Gemini run records remain historical and unchanged.


## Dedicated publishing identity ? 19 December 2026

The new GitHub adapter authenticated as Robseeeee using the dedicated external token (evidence/github-dedicated-adapter-check.json). Future generated product repositories are configured public. Git/API authentication selection, namespace restrictions and publication flow have 15 offline tests; the full suite passes 168 tests (evidence/github-publishing-offline-tests.json). No external repository, issue or push was performed; write permissions remain unverified. See GITHUB_PUBLISHING_SETUP.md. This supersedes older statements that the new account is unconfigured, but does not clear the paid-builder or retry-race blockers.


## Local preparation after explicit approval ? 19 December 2026

The $3 total OpenRouter cap is enabled. Both selected builders passed tiny full-prompt code generation and isolated echo execution; the examiner answered a free-tier connection check. Reported OpenRouter spending is $0.00065184 across four requests and remains in the persistent budget. The duplicate-reply race was fixed; the unchanged offline simulator passed 27/27 with zero network requests. Final regressions passed 172 tests. Historical unfinished orders are not automatically resumed by the reusable worker. See LOCAL_PREPARATION_COMPLETE.md and evidence/local-ready-for-contract-check.json for exact evidence. No Sim Hours actions were performed. Actual complex client generation/outcomes, real endpoint checks and GitHub write permissions remain unverified.


## Actual automatic publishing check ? blocked

The actual harness Pipeline passed its synthetic five-case gate and no-op mutation, then invoked repository creation automatically. GitHub rejected POST /user/repos with HTTP 403: Resource not accessible by personal access token. No repository, issue, push or release completed. Evidence: evidence/harness-github-publication-20261219T104310Z.json; see HARNESS_PUBLICATION_TEST.md. Token permission correction is required before a publication-required graded run. The earlier account identity verification and offline push tests do not establish successful publishing.


## Publishing verified after token update ? 19 December 2026

The harness's own Repositories.prepare/commit methods automatically created the public synthetic test repository, opened issue 1, pushed commit f37bbf3d1443e76e5bd8d595d898ec2eefac5b5b, and verified its remote SHA. Repository: https://github.com/Robseeeee/trp2-product-publishing-check-20261219t104310z. Evidence: evidence/harness-publishing-retry-20261219T110157Z.json. This resolves the earlier 403 blocker for the tested account/token and publishing path. The synthetic app had previously passed its checks; this retry used no model calls or Sim Hours access. Original failed attempts remain preserved. Full Larkspur behavior is still unverified.


## Relay outage recovery ? local verification

The polling worker now catches transient connection failures during startup and reconnect attempts instead of exiting on the second HTTP 503. Eight mocked recovery tests and all 180 regressions passed (evidence/relay-reconnect-offline-tests-20261219T112306Z.json). See RELAY_RECOVERY_FIX.md. No live Relay check/restart was performed; upstream availability and real health latency remain unverified.
## 19 December: Larkspur attempt 3 and offline follow-up

The third graded Larkspur attempt (run `01a28eb0-2386-76c3-8b2a-5dc22e965da0`) closed at 4. Discovery surfaced 2 of 7 hidden requirements; two generated candidates failed the independent gate, so no application was released and acceptance traffic did not start. The local gate failure code is preserved in `evidence/factory-errors.jsonl`; the failed candidates and prior run evidence remain unchanged.

After that run, discovery now prioritizes each person's published suggested questions and a first question for every listed person. Gate repair feedback and local failure summaries are restricted to rule IDs and generic error/diagnostic categories; hidden case IDs, fixtures and expected outputs are not copied into builder feedback or the summary. Relay replies are persisted before send and retried verbatim after transient transport failures; retries do not dispatch the order again. The focused suite passed 62 tests and the full offline suite passed 205 tests. `git diff --check` passed. No later Sim Hours run verified these changes. A reply that has already expired cannot be recovered, and successful complex generation still needs a new authorized run.

## Week 2 current evidence and limitations

The latest Larkspur run closed at grade 4 after surfacing 2/7 discovery requirements. Both candidates failed the independent gate; no release or acceptance traffic occurred. Evidence: run 01a28eb0-2386-76c3-8b2a-5dc22e965da0, evidence/factory-errors.jsonl and ledger/factory-stages.jsonl. Do not claim Friday client completion.

The local Factory/Relay rehearsal passed 27/27 scripted checks with zero outbound HTTP attempts. It used synthetic services, replayed model outputs and a hand-authored financial fixture. Evidence: evidence/local-platform-simulator.json and LOCAL_SIMULATION_REPORT.md. It is not an official check or Larkspur result.

The harness's publication adapter succeeded on one public synthetic repository, issue and commit, but no product was published for Larkspur because the build gate rejected it. Evidence: evidence/harness-publishing-retry-20261219T110157Z.json.

A client should require a successful actual-client release and traffic run, inspect the conversation/mold and independent checks, and verify repository commits and delivery records before relying on this harness.

## Active model roles — 20 December 2026

The active local configuration now selects Gemini 3.5 Flash Lite as builder and NVIDIA Nemotron 3.5 Lightning as examiner; OpenRouter spending is disabled. The NVIDIA route requests JSON mode and receives each operation's schema for local validation; optional JSON Schema and `nvext.guided_json` modes are gated by explicit endpoint capabilities. Evidence: `harness/factory_models.py`, `harness/factory_validation.py`, `harness/factory_config.py`, and `tests/test_factory_nvidia_structured.py`. No real provider request or new complex scenario was made after this adapter change, so remote parameter acceptance, quota availability and improved build/examination quality remain unverified. Earlier run records retain their original model choices.

## Post-run offline discovery hardening — 20 December 2026

The fourth Larkspur attempt closed at grade 0 before release because the discovery plan exceeded its question limit on both generated attempts. Discovery now bounds optional questions and safely normalizes malformed optional policy and practice reads. Builder repair feedback now identifies missing read-fixture tool names without exposing private examiner case contents. Evidence: `harness/factory_discovery.py`, `harness/factory_pipeline.py`, `harness/factory_validation.py`, `tests/test_factory_validation.py` and `tests/test_factory_build_safety.py`. The full offline suite passed 208 tests, including mocked Relay 503 reconnect cases. This is local regression evidence only; it does not prove a fresh Sim Hours build, live Relay stability, or successful independent examination. No post-fix Sim Hours run has been made.
