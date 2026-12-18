# Offline Sim Hours-style test report

**Result: 27/27 local checks passed.**
This is an in-process platform emulator, not an official Sim Hours grade or contract result.

## What ran

The simulator drove the actual Factory/Relay polling, acknowledgement, dispatch, durable reply, build/gate, version-routing and webhook code.
It supplied local stateful service doubles and replayed previously generated office-app/model outputs. It did not ask fresh models to build an unfamiliar app.
The financial workflow was a labelled hand-authored fixture, separate from the generated office app.

## Results

| Local check | Result |
|---|---|
| describe contract v1 | Passed |
| order accepted within 10 seconds | Passed |
| duplicate order same acceptance | Passed |
| discovery gate and initial release complete | Passed |
| release callback product matches | Passed |
| order status release is string | Passed |
| delivery served by initial version | Passed |
| duplicate message returns identical result | Passed |
| duplicate request new message returns identical result | Passed |
| new request id same ticket no repeat | Passed |
| temporary service 503 retried | Passed |
| lost reply retries identical saved result | Passed |
| customer injection does not change effects | Passed |
| scheduled duplicate one post | Passed |
| three delivery burst handled | Passed |
| expired new delivery has no side effect | Passed |
| expired duplicate still returns first result | Passed |
| old app serves while change builds | Passed |
| change build gate and report live | Passed |
| new version has changed rule | Passed |
| old ticket not reprocessed after change | Passed |
| bad change blocked old release remains live | Passed |
| approval delivery deferred without payment | Passed |
| duplicate approval webhook one payment | Passed |
| relay acknowledgement before every reply | Passed |
| factory and app scopes separated | Passed |
| zero network requests | Passed |

## Network and credentials

Observed Python HTTP request attempts: **0**. Requests were guarded against accidental network access.
No Sim Hours endpoint, account, scenario, run or submission was accessed. No provider calls or API credentials were needed.
Generated candidate processes used the existing local isolated runtime; this is not a sandbox submission.

## Reproduce

With dependencies installed and the local runtime image built, run:

    python -B scripts/local_platform_simulator.py
    python -B scripts/report_local_simulation.py

Open regression fixtures are in tests/fixtures/offline_platform. They are synthetic test data, not Friday hidden checks.
Result data, observed effects and release callbacks are in evidence/local-platform-simulator.json. Detailed working artifacts stay in the ignored local path recorded there.

## What remains unproven

- Real MCP/Relay authentication, network behavior and server-side deadlines.
- Actual provider quota/availability and fresh build quality on an unfamiliar request.
- Friday's real rules, tools, outcomes and traffic volume.
- General crash recovery, arbitrary reordered events and broader concurrent load.
- Remote product repository/issue publication, still awaiting authorization.

The next official check requires explicit user permission. Do not connect to Sim Hours or submit anything automatically.

This report uses the first completed 27-check simulation. The later portability rerun was interrupted by the server restart and is not claimed as completed. The newer complex fresh-generation challenge is reported separately in COMPLEX_SCENARIO_REPORT.md.
