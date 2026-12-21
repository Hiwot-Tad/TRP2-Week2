# Phase 1: reliability and release-safety report

Completed locally on 19 December 2026. This phase is an engineering change, not a Sim Hours run or score.

## Result

The harness now validates generated structures before use, makes at most one correction request for each malformed structured result, rejects recognizable incomplete source before black-box execution, and distinguishes a failed candidate from a serving release whose notification failed.

The final full regression suite passed **136 tests**, including **32 new tests**. Actual command output is preserved in [evidence/phase1-offline-tests.json](evidence/phase1-offline-tests.json). The earlier complex failure is unchanged and remains primary evidence of actual fresh complex-application generation: no application was released in that challenge. It has not been rerun after these fixes.

## Files and changes

| File | Purpose |
|---|---|
| harness/factory_validation.py | New stage schemas, sanitized validation errors, service-argument validation, and bounded correction helper. |
| harness/factory_models.py | Classify malformed JSON/fences and truncated model output as structured-output failures; preserve private response receipts and existing JSON normalization behavior. |
| harness/factory_discovery.py | Validate question plans, persona IDs, policy/probe arguments, mold structure/evidence and follow-ups before using them. Supply actual tool schemas for argument correction. |
| harness/factory_pipeline.py | Validate/repair examiner and builder structures; reject source placeholders before examination; retain independent gate, mutation check, health check and source-commit sequence. |
| harness/factory_gate.py | Validate nested examiner case structures, rule membership, unique case IDs and assertion indexes; retain previous behavioral and financial checks. |
| harness/factory_relay.py | Preserve the old live version when a candidate fails. If notification fails after a checked version starts serving, record deploying/release_ack_pending. A later build retry can resend the notification without regeneration; refuse to reactivate an older superseded release. |
| tests/test_factory_validation.py | 15 offline validation and correction tests. |
| tests/test_factory_build_safety.py | 17 offline completeness, examination, pipeline and live-version safety tests. |
| evidence/phase1-offline-tests.json | Actual executed test commands, exit codes and outputs. |
| CLAIMS.md; docs/SATURDAY_KNOWN_GAPS.md | Append current evidence and explicit remaining limits. |

## What was fixed

1. Malformed builder JSON previously escaped before the ordinary source repair loop. A specific structured-output error now reaches a bounded correction helper. Two invalid responses stop safely; arbitrary trailing text is not discarded.
2. Missing fields and wrong types are rejected, including non-boolean default flags and malformed nested examiner assertions. Errors identify the stage/field/schema condition without copying hidden fixture values into feedback.
3. Invalid generated policy-read and practice-probe arguments are checked against the available service schemas before any planned questions or probes execute. An invalid plan gets one correction opportunity; persistent errors stop the build. Mutating/control probes remain refused.
4. Executable Ellipsis, pass-only/docstring-only/empty-return functions, explicit NotImplementedError, missing directly referenced handle_* or _handle_* functions, and incompatible handle signatures are rejected before candidate examination. Comments and Ellipsis in type annotations do not trigger placeholder rejection.
5. A candidate rejected structurally or by the independent gate cannot reach release commit or activation. Existing valid releases stay available.
6. A failed external release acknowledgement no longer incorrectly labels the already-serving version as a failed candidate or triggers a replacement build when the notification is retried.

## Tests actually executed

```text
python -B -m unittest discover -s tests -p test_factory_validation.py -v
python -B -m unittest discover -s tests -p test_factory_build_safety.py -v
python -B -m unittest discover -s tests
```

Final results: **15/15**, **17/17**, **136/136** passed respectively. An intermediate full run passed 132 before four additional review tests were added; the saved final evidence records 136.

Coverage includes valid output; malformed JSON; missing fields; incorrect types; invalid tool arguments; exhausted correction; retained raw-response receipt; provider/quota errors escaping JSON correction; malformed fences; incomplete handlers; legitimate conditional handoff; harmless comments/annotations; failed candidate retaining the live version; notification retry without rebuild; superseded-version protection; an examiner rejecting an all-escalation fake; and a valid candidate continuing through the existing pipeline with runtime, repositories and world mocked.

The tests use temporary databases/directories and mocked provider/world/runtime/repository objects. New tests block socket connection attempts. No Docker process, Relay worker, live Sim Hours tool, API key, paid/free provider request or GitHub publication was used. Product source, old state databases and Wednesday/complex-failure evidence were not changed. No existing test or examiner assertion was removed or weakened.

## Remaining limits

- A schema-valid output may still be wrong. These tests do not demonstrate that a model now generates correct complex business logic.
- The frozen complex challenge has not been rerun. Its original malformed JSON, incomplete source and examiner rejection remain preserved in COMPLEX_SCENARIO_REPORT.md and the original evidence files.
- Static completeness checks are conservative heuristics, not whole-program verification. Indirect dispatch, deceptive nonempty code and other placeholder patterns may evade them. Legitimate intentionally empty helper functions can be rejected and should instead be omitted or implemented explicitly.
- Backward compatibility preserves the minimum existing mold contract (rules/defaults); descriptive fields are checked when provided. Exact external event/payload catalog preservation, deeper rule completeness and discovery redesign are separate work.
- Independent examiner quality still depends on realistic evidence/contracts. An all-escalation app fails when ordinary-work effects are asserted; rule-ID coverage alone cannot prove that the examiner wrote good business tests.
- One correction may still fail or exceed the unchanged per-order call/input limits. Provider transport/auth/quota failures do not receive schema-correction retries. Truncation can recur; this phase does not raise output limits or add a paid fallback.
- A release notification failure leaves an explicit pending state. Retrying build for that order resends its notification; an autonomous persistent retry scheduler and crash-safe distributed release transactions were not added.
- Existing per-product serialization, event-worker startup, pending approvals across policy changes, recovery between effects/state writes, and the 60-second delivery SLO still need realistic end-to-end evidence.
- OpenRouter's new key and the public GitHub publishing identity were not wired or used. No model choice, spend authorization, repository creation or remote push is included in Phase 1.

## Next step requiring approval

This phase is complete. Before any provider-backed rehearsal, GitHub integration/publication or Sim Hours access, obtain permission for that specific next step. A paid provider test additionally needs a spending cap. Do not call the harness final-ready based on the local unit tests alone.
