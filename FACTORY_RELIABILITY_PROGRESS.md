# Factory Reliability Architecture Progress

Updated: 2026-12-21 (Africa/Nairobi)

## Guardrails

- No Sim Hours calls, live attempts, live acceptance traffic, or final-run marking were performed for this work.
- Existing working-tree modifications and historical evidence were preserved. No reset/checkout was used.
- The Summit Outfitters scenario is local and synthetic. Its provider-backed run is evidence of the pre-coverage-repair implementation; the new coverage-repair behavior has so far been verified with mocked offline tests.

## Lifecycle map (current implementation)

| Stage | Primary code | Input/output contract | Main gate / known limit |
|---|---|---|---|
| Discovery | `harness/factory_discovery.py` | world brief, people, policy/service schemas and answers → evidence-backed mold | `PLAN`/`MOLD` in `harness/factory_validation.py`; rule/workflow links, event and operation checks. Discovery completeness is questionnaire-driven and cannot establish hidden requirement coverage. |
| Requirements/mold | `harness/factory_validation.py`, `factory_discovery.py` | rules, workflows, approvals, transitions, evidence and unresolved items | Structural and semantic checks aggregate many errors. Capability schemas come from the world; control tools are now excluded at this boundary. |
| Application | `harness/factory_pipeline.py` | mold + service schemas → implementation plan and Python source | `BUILDER` schema, operation/order checks, static checks, isolated runtime. Model output can still be syntactically valid but semantically incomplete. |
| Examiner | `harness/factory_pipeline.py`, `harness/factory_gate.py` | independent mold + service contracts → suite, fixtures and observable assertions | `SUITE` schema plus semantic coverage checks. Targeted case repair and suite coverage regeneration are separate mechanisms; their interaction caused the current class of failure. |
| Independent execution | `factory_gate.py`, `factory_runtime.py` | candidate + examiner suite + fake/service fixture environment → observed calls, statuses, state and verdict | Host-side gate, isolated candidate execution and release rejection on failure. Generated fixture completeness and scenario coverage remain risks. |
| Release/change | `factory_pipeline.py`, `factory_relay.py`, `factory_records.py` | passing candidate → versioned release and change report | Candidate health and examiner gates protect the selected release. Full live operation is not established by offline tests. |

## Historical regression inventory

| Failure pattern | Evidence / classification | Status |
|---|---|---|
| Malformed or truncated builder JSON | Historical complex challenge reports and model receipts; model-output/schema | Bounded parsing/correction exists; full build reliability remains unproven. |
| Wrong mold field types, empty exceptions, unmapped rules | `.state/complex-challenge/1797780420726130700/` and validation logs; schema/semantic/repair | Aggregated mold validation and correction tests exist. |
| Nemotron examiner generation timeout | `.state/complex-challenge/1797784163709548500/`; provider/orchestration | Bounded deadlines/retries and observability exist; fresh end-to-end recovery evidence is incomplete. |
| Examiner fixture missing `response` | Historical run `179778...` evidence; schema/repair | Schema-derived fixture contract and regressions exist. |
| Larkspur T3 without observable assertions | Run `01a29478-4f21-7173-8ddd-649f809242c0`; semantic/repair | Assertion validation and targeted repair tests exist; historical run itself remains failed evidence. |
| Discovery control operation (`ask_person`) entering mold workflow | `.state/complex-challenge/1797838665237413600/`; capability | Fixed at mold generation and validation boundary; regression test passes. |
| Summit suite omitted scheduled W9/R13/R14 and had incomplete actions/order | `.state/complex-challenge/1797840489997696100/`; examiner coverage/repair orchestration | Coverage-plan and suite-level repair fixes implemented in this checkpoint; mocked tests pass, model-driven rerun pending. |

## Phase plan and status

### Phase 0 — Baseline and audit

Status: **baseline recorded; architectural inventory in progress**.

- Current pre-phase baseline after the capability-boundary change: `python -m unittest discover -s tests -v` — **324 passed**.
- Current working checkpoint after this phase’s edits: same command — **326 passed**.
- Historical failure artifacts preserved. Current source has separate schemas in `factory_validation.py`, semantic operation/assertion checks in `factory_gate.py`, capability exclusions in `factory_runtime.py`, and correction permission derivation in `factory_pipeline.py`.
- Plan: consolidate capability and assertion contracts; add cross-component tests; fix artifact-boundary validation; make repair transactional and coverage-aware; then improve generation and discovery with bounded local evidence.

### Phase 1 — Contracts and capabilities

Status: **partial; exit gate not yet met**.

Changes in this checkpoint:

- `harness/factory_discovery.py`: derive `service_schemas` before mold generation; use it in prompt, validation and return value. `Discovery.validation_report` strips factory control tools even if supplied a full world schema map.
- `harness/factory_pipeline.py`: add `_examiner_coverage_plan` derived from the mold; pass it to initial examiner generation and suite-level coverage repair. Suite coverage repair now runs even when case-level repair scopes also exist (changed a mutually exclusive `elif` into an independent condition).
- `tests/test_factory_validation.py`: reject a control-plane tool as a mold workflow operation.
- `tests/test_factory_examiner_generation.py`: verify coverage-plan content and that suite-level repair sees an omitted workflow/rule despite a separate local assertion failure.

Tests:

- `python -m unittest tests.test_factory_validation -v` — **58 passed**.
- `python -m unittest tests.test_factory_examiner_generation -v` — **47 passed** after the coverage additions.
- `python -m unittest discover -s tests -v` — **326 passed** after the final code changes.

Still required for Phase 1 exit:

- Consolidate assertion type definitions used by `SUITE`, `validate_suite`, and repair permission schemas.
- Audit and derive operation/event capability views from one explicit registry contract.
- Add cross-component schema/permission tests proving generation, validation, repair and execution agree.

### Phase 2 — Artifact-boundary validation

Status: **pending**. Existing gates cover many schema/reference/coverage rules, but historical replay at each earliest boundary has not been completed.

### Phase 3 — Transactional repair

Status: **partial**. Examiner patches are field-scoped and checked on copied candidates; new suite-level coverage regeneration is now reached alongside case-level errors. Need tests for patch preservation, candidate hashes, regression checks, and all historical repair patterns together.

### Phase 4 — Generation reliability

Status: **partial**. Provider timeouts, transient errors and truncation have bounded paths and tests. Prompt sizing, resumable checkpoints and repeatable actual-model lifecycle performance remain unverified.

### Phase 5 — Discovery

Status: **partial**. Stakeholder-specific follow-up questions and coverage dimensions exist. They are not proof of requirement completeness; an evidence-backed unresolved-requirement matrix and evaluation on authorized scenarios remain needed.

### Phase 6 — Complete lifecycle

Status: **not passed**. Latest fresh Summit Outfitters provider-backed run reached examiner generation but failed coverage validation; 0/26 cases ran and no release occurred. The coverage fix added after that run is only mocked-test verified. Three consecutive successful local runs, all 26 cases, and release safety evidence are outstanding.

## Current blockers and next actions

1. A Summit Outfitters fresh run against the new coverage-repair code was attempted at `.state/complex-challenge/1797843671327072500/`. It failed before discovery on the configured Gemini builder route with `ConnectionError`, `ModelTransportError`, HTTP status null, and one request attempt. No provider response, cases, release, or simulated effects were produced. This is classified as an environmental/provider-transport blocker, not evidence for or against the coverage fix.
2. The previous provider-backed run at `.state/complex-challenge/1797840489997696100/` is pre-fix for suite-level coverage repair; it does not verify W9/R13/R14 repair.
3. Continue Phase 1 by centralizing assertion contracts and testing repair-schema compatibility; rerun the local scenario only when the configured free provider is reachable.
4. Do not claim live readiness. No Sim Hours attempts may be consumed under the active task constraints.

Supporting latest pre-fix provider-backed run: `.state/complex-challenge/1797840489997696100/report.json`, `ledger/factory-stages.jsonl`, `evidence/factory-validation.jsonl`, and `evidence/factory-examiner-generation.jsonl`.

## 2026-12-21 continuation: provider-backed coverage and mold-link findings

This continuation preserved the above history and added fresh isolated runs. No Sim Hours, GitHub, or business-service endpoint was contacted. The configured model ledger reported zero cost on each completed provider request.

### Confirmed findings and changes

- A fresh run `.state/complex-challenge/1797853482625761400/` reached mold and examiner generation. Nemotron returned a focused case for the wrong branch; it asserted neither requested operation. The candidate proposal and exact failure are preserved in `.state/examiner-generation/.../focused-coverage-failed-1.json` and `evidence/factory-examiner-generation.jsonl`.
- A fresh run `.state/complex-challenge/1797853798506147500/` failed at mold mapping validation. The generated rule and workflow objects declared overlapping links on only one side. The bounded model correction fixed most links but left eleven reverse-link diagnostics.
- `harness/factory_discovery.py`: added `normalize_rule_workflow_mappings`. It mirrors only a pair explicitly named on either side between existing operational rules and existing workflows. It preserves unknown references and malformed types for normal validators to reject, and logs reconciliation changes.
- A fresh run `.state/complex-challenge/1797854116852008300/` verified mold mapping reconciliation and generated an examiner suite. It then exposed an invalid ordering assumption: the mold listed mutually exclusive conditional operations, while the coverage planner demanded all steps in one case. The run is preserved; it executed 0/26 business cases.
- `harness/factory_pipeline.py`: ordering obligations now compare operation sequences within explicit condition groups (including the shared unconditional group). Focused coverage uses exact operation targets, workflow step details, relevant schemas, and batches no larger than two obligations. Ordered-path obligations are prioritized before isolated operation gaps. The response schema now caps returned test count to the active batch size.
- A fresh run `.state/complex-challenge/1797854503288872700/` verified the new mold reconciliation and passed initial examiner generation, but a later focused repair timed out at 120 seconds. It executed 0/26 cases.
- A fresh run `.state/complex-challenge/1797855475465040400/` passed mold validation and merged three coverage batches, growing its suite from 15 to 19 cases. The bounded four-batch correction budget ended with sixteen uncovered operation/order obligations. No case ran and no release occurred.
- A fresh run `.state/complex-challenge/1797855824374417400/` passed mold validation and merged four examiner coverage batches. The deterministic gate stopped with sixteen uncovered obligations; no business case ran and no app was released. The final state and all batch records are in that run's `report.json` and `evidence/factory-examiner-generation.jsonl`.

### Verification after these changes

- `python -m unittest discover -s tests -v` - **340 passed** (latest full run before the final ordering-priority reorder; the targeted priority test then passed separately).
- Focused examiner generation suite - **52 passed** before the final priority reorder; the directly affected ordering-priority test passed after that reorder.
- Focused mold mapping reconciliation tests - **3 passed**.
- Focused semantic gate suite - **11 passed**.
- `git diff --check` passed before the last small prompt/priority edits; rerun it before committing.

### Current phase status and next work

- Discovery -> mold now has an evidence-backed canonical link normalization, but discovery quality and mold semantics are not proven end to end.
- Examiner coverage generation can make measurable progress and no longer assumes mutually exclusive conditional steps are one path. The fixed four-request coverage budget remains too small for some generated molds (the latest run had 33 obligations and sixteen left after four requests). Focused output truncation was reduced with a batch-sized schema, but successful complete coverage with the newest schema cap has not yet been demonstrated against the real model.
- The latest provider-backed runs have **0/26 business cases executed, 0 releases, and no business effects**. Do not claim full lifecycle reliability, production readiness, or success.
- Next: rerun the full suite and diff check; run a fresh isolated challenge with order-prioritized batching and the batch-sized output schema. If coverage still exhausts, redesign obligation grouping so one request repairs a complete meaningful workflow path without exceeding the existing bounded budget. Continue to preserve run artifacts. Only after a suite validates should verification proceed to candidate generation, 26-case execution, and release-gate behavior.

\n