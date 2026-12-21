# Mold rule registry and workflow preflight

The mold is the versioned requirements record used by implementation and independent examination. It is produced from the order, stakeholder answers, policy pages and published service/event schemas. Model output is only a proposal; `MOLD` schema validation and `Discovery.validate` run before the pipeline can generate application code.

## Rule registry

Each rule has a unique `R<n>` ID, description, `evidence_sources`, status (`confirmed`, `assumption` or `unresolved`), category (`operational`, `global_policy` or `informational`), applicability conditions, required behavior, approval requirements, system dependencies, workflow IDs and verification requirements. The prompt instructs the model to retain existing IDs across change orders, and the validator prevents a new rule from reusing a prior number. Evidence and uncertainty remain explicit. A rule with no workflow must include a concrete `non_workflow_reason`.

Operational rules must map to a workflow. `rule.workflow_ids` and `workflow.source_rule_ids` must agree exactly in both directions. A global policy can apply to several workflows. A global policy with no workflow and an informational rule must state why no workflow applies; informational rules cannot be attached to workflows. This avoids adding a dummy workflow to satisfy coverage.

## Workflow structures

Every workflow has exact event triggers, preconditions, sequential service steps, approval rules, state transitions, postconditions, exception handling and explicit success/failure/duplicate behavior. `approval_rules` and `state_transitions` are arrays; an inapplicable list is `[]`. Approval records name their source rule, condition, approver role, channel and operation that must wait. State transitions use typed `from`, `to`, `trigger` and optional `condition` fields.

Preflight rejects malformed nested types, missing or duplicate IDs, unknown evidence/rule/workflow/tool references, mismatched rule mappings, unsupported triggers, nonsequential steps, approvals not tied to a mapped rule or workflow operation, contradictory transitions for one state/trigger pair, invalid conflict references and unresolved critical questions/conflicts. No normalization turns arbitrary model strings or objects into arrays.

## Correction behavior

Schema validation reports multiple failing paths in one response, including expected and actual types without echoing arbitrary invalid values. Semantic errors identify the affected rule/workflow IDs. A bounded correction sends the same model the validation diagnostics and its previous candidate, requesting a complete corrected object that preserves valid content. Every response is revalidated; exhausted corrections remain failures. The attempt limit is unchanged.

The configured Gemini adapter receives the operation-specific mold JSON Schema through `generationConfig.responseJsonSchema` with JSON MIME mode. Array, string and numeric bounds are omitted from the provider copy when they add decoding-grammar cost; the full host schema still enforces them. The NVIDIA adapter receives only the structured-output mechanism enabled for its configured endpoint. Provider-level constrained generation can reduce type drift but does not replace host validation; schema features omitted or unsupported for generation are still checked by the host validator.

## Limits

The host can deterministically verify structure, IDs, references, operation names, ordering metadata and declared approval/transition consistency. Natural-language contradiction discovery still depends on the requirements model correctly declaring a conflict. The harness cannot prove that every conflict in stakeholder prose was found; a missing conflict report must remain a known limitation and should be checked in review or by additional evidence-backed tests. Passing mold preflight is not proof that generated application behavior is correct; the independent examiner and release gate remain required.
