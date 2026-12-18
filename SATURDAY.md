> Current local evidence: LOCAL_READY.md. The generated initial build and generated change passed. Sim Hours verification still requires explicit permission.

# Saturday factory work: current scope and run instructions

The user's tutor update removes the sandbox submission. The final operates through Relay. Local Docker is used for isolation only; no sandbox image submission is planned.

## Run the reusable factory

1. Install Python requirements: `python -m pip install -r requirements.txt`.
2. Start Docker Desktop, then build the isolated runtime: `docker build -t trp2-factory-runtime:1 runtime`.
3. Copy factory.example.json to an ignored local configuration and replace model placeholders with tested IDs. Put credential files outside the repository.
4. Check configuration: `python scripts/factory_preflight.py .state/factory.json`.
5. Start ONE worker: `python -X utf8 -m harness.factory_relay C:/Users/Hp/.config/trp2/week2-relay-registration.json .state/factory.json`.
6. Wait for the worker's connected event before Check health. Then Check contract, then the separate factory-contract-check scenario.
7. Do not spend a Friday assignment attempt until engineering checks pass. Start through My agents -> Endpoints. Manual play does not use this worker.

The Wednesday `python -m harness.relay ...` command remains available for historical worked-case operation. Do not start both workers on one endpoint.

## Design

Discovery reads the actual view and service schemas, asks the people exposed by that run, reads policies and may perform bounded read-only practice probes. The mold records cited rules, defaults/reasons, event kinds, timezone and success criteria. Each new change discovers a new mold based on the prior release.

A hosted builder generates standard-library Python. A different hosted examiner generates black-box cases from the mold and service contracts, without receiving candidate source. Hidden fixtures remain in .state/examiner. The builder sees only rules and controlled failure codes, not fixture contents. Containers see only candidate source and the runtime SDK: no project root, keys, hidden tests, network or Docker socket.

The SDK brokers schema-checked world calls and durable app state. Mutations require broker-issued stable keys bound to the exact tool and arguments. The generated code still must implement actual business rules, approval checks and correct key scope; the gate checks outcomes.

Every rule must appear in the examiner coverage map. Financial cases repeat. A no-op mutation must fail. Passing a generated suite is not proof that the suite is complete; review the evidence and disclose gaps.

A candidate is checked before a real source/mold commit. Remote publication is required by default. Existing live versions stay present; a new release is registered in durable storage and the live pointer changes only after the gate and import-health check. Each handler captures a version. A failed build keeps the old pointer. Current execution starts an isolated process per event; this is not a persistent web server per product.

## Access, budget and kill control

Use test-mode Sim Hours services only. Free routes only; no paid fallback. Configuration caps generation calls, input size, output size, tool calls, retries and event time. Create .state/STOP-<run_id> to stop new model and live app work for that run. In-flight external effects cannot be undone.

Factory and app credentials are broker-only. GitHub credentials stay on the host. The factory must be explicitly authorized before creating repositories/issues. Private repo visibility also needs a grading-access decision.

## Evidence and known unfinished verification

See FACTORY_RESULTS.md and CLAIMS.md. Local invented-client smoke checks are not a Friday score. The generated app has not yet been demonstrated on the unknown client's real services or deadlines. Release acknowledgement recovery and process restart between workflow steps need additional proof. Per-product serialization protects shared state but may constrain burst throughput. No end-to-end Friday availability claim is made.

The stored examiner suite uses a declarative fixture format, not arbitrary examiner Python. Its checks are separate from the builder, but output-shape fidelity depends on service documentation, actual probes and the examiner's accuracy. Only a no-op planted mutation is currently automated; broader targeted threshold/approval mutations are future work.

Python timezone data inside the minimal candidate image must be checked for the actual client's zone. Apps needing non-standard packages are outside the current runtime contract. Full Friday discovery/build and its change must happen only after opening and receipt of an actual order.

## Final records

Preserve Wednesday history and original failures. Log actual model usage, stage timings, questions, releases and deliveries. Generate tables from records, label configured free pricing versus actual invoices, and never present unmeasured hosting/development cost as zero.

Final artifacts remain the Friday Sim Hours run plus the harness/product repository links and final commit under the tutor's revised instructions. Recheck the actual assignment page for allowed attempts, selection rules, grading access and deadline.
