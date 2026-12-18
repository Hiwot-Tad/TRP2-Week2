# Reusable Relay factory design

The factory is an outer delivery harness, separate from the frozen Wednesday refund app. Its front door is an authenticated outbound Sim Hours Relay worker. Four Factory tools accept orders, describe readiness, report state and serve live deliveries. Relay message IDs, order IDs and delivery IDs have durable first-result caches; business effects additionally use stable action keys.

Discovery reads the run's actual view, persona IDs, policy pages and tool schemas. A model plans focused questions; actual answers receive evidence IDs. A validated mold links every rule to those IDs and marks defaults/reasons. Initial and change orders get separate molds. The new client is not assumed to be Halden Trail.

The stage routes are explicit: NVIDIA Nemotron Lightning for discovery/mold/implementation, Gemini Flash-Lite for the independent examiner. Exact model IDs, input/output usage, prompt/response hashes, elapsed time and outcomes are ledgered. These choices are candidates under test, not a claim of comparative model superiority. Generation is bounded by order call budget, prompt/output size, pacing and timeouts; no paid fallback exists.

The builder returns Python source implementing handle(event). It gets the mold, public SDK and service contract, never private examiner fixtures. The examiner gets the mold/contracts, not implementation, and emits declarative black-box cases. The host validates rule coverage and repeated financial cases. A host-only gate runs candidates against fixtures through the same runtime broker. Only error/rule diagnostics return to the builder. A no-op planted mutation must be caught. This does not prove all rules are tested deeply; fixture realism and additional targeted mutations remain important gaps.

Generated code executes in a non-root Docker process with no network, no credentials, read-only mounts, resource/time/tool-call bounds and no Docker socket. Its only mounts are candidate source and an SDK/worker snapshot. Private suites and the project root are not mounted. The SDK forwards schema-validated tool requests and durable app-state operations to the host. Control-plane tools are refused. Mutations require a broker-issued key bound to the exact tool and arguments; using one key for a note and a status update is rejected.

A passing candidate receives an import-health check, product issue and source/mold commit. Remote release publication is required by default; practice-only engineering configuration can explicitly keep repositories local. Release records retain each immutable candidate path. Delivery handlers capture a serving version before invocation. New healthy versions replace a durable routing pointer, while old code/SDK snapshots remain available to handlers already using them. A failing build does not change the pointer. One process is created per event, rather than a persistent server for each product.

The live app sees only simulated app-token service capabilities; discovery and release use factory credentials. Virtual event timestamps determine business dates. The generated application must still implement client-specific approval verification, pending-work policy snapshots, schedules and exception handling; host infrastructure is not a substitute for those rules.

The per-product execution lock serializes app state transitions across versions. This favors consistent state but needs real burst-latency testing. Stable action keys and first replies protect observed retries; complete crash recovery and release-notification reconciliation are not yet proven. Test suites and synthetic runs establish engineering checks only, not Friday outcomes.

Evidence: harness/factory_*.py, runtime/, tests/test_factory.py, conversations/*-factory.jsonl, ledger/factory-stages.jsonl and evidence/factory-*.jsonl. Wednesday evidence remains separate. The tutor removed the sandbox submission; Docker here is local isolation, not that submission.


Local build/change verification: LOCAL_READY.md and evidence/factory-change-smoke.jsonl. Historical Wednesday architecture: docs/WEDNESDAY_DESIGN.md. No Sim Hours sandbox submission is planned.
