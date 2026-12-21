# TRP2 Week 2 — Verified Delivery Harness

This repository contains the Week 2 Factory/Relay harness, its implementation and evidence. Wednesday Halden Trail and Friday Larkspur results are reported separately.

## Current verified position

- Wednesday Halden Trail's selected final run scored 99 (40/41 outcome checks, 17/17 discovery requirements, and no unsafe effects). See RESULTS.md and WEDNESDAY.md.
- Four Larkspur runs are recorded: grades 0, 6, 4 and 0. The best recorded score is 6; the latest run (01a28f27-c41a-745d-ac47-df270d18a18c) closed at 0 after discovery-plan validation exhausted its correction budget. No Larkspur application was released and no acceptance traffic was served. See RESULTS.md and the run records in evidence/.
- A separate offline Factory/Relay simulation passed 27/27 checks with zero outbound HTTP attempts. It replayed saved model outputs and used synthetic services plus a hand-authored financial fixture. This is engineering evidence, not a Larkspur result or Sim Hours grade. See LOCAL_SIMULATION_REPORT.md.
- The Larkspur attempt's four OpenRouter builder requests reported $0.01286324 total in ledger/factory-stages.jsonl. No real acceptance deliveries occurred.

## Run locally

Use Python 3.12 and follow SATURDAY.md for Relay and local runtime setup. Keep credentials outside the repository. Starting the worker can connect to Sim Hours; that is a live action and not part of the offline simulator.

Run the offline rehearsal:

    python -B scripts/local_platform_simulator.py
    python -B scripts/report_local_simulation.py

Run repository regression tests:

    python -B -m unittest discover -s tests

## Submission evidence

- DESIGN.md — architecture and safety boundaries.
- RESULTS.md — actual Sim Hours results and clearly separated offline evidence.
- CLAIMS.md — claims, evidence and limitations.
- RELEASES.md, ledger/, conversations/, deliveries/ and evidence/ — preserved records.
- docs/SATURDAY_KNOWN_GAPS.md — unresolved risks and verification gaps.
- COMPLEX_SCENARIO_REPORT.md — the unreleased complex-build failure.

The offline simulation does not complete Larkspur. The current Larkspur attempt did not release an application. Sim Hours actions require the user's explicit direction.
