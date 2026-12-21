# Week 2 Larkspur result

Four Larkspur runs are recorded. The latest is `01a28f27-c41a-745d-ac47-df270d18a18c`, closed at grade 0 after discovery-plan validation exhausted its correction budget. No application was released and no acceptance traffic was served in that run.

| Run | Grade | Recorded outcome |
|---|---:|---|
| 01a28e3f-4df6-77c8-8306-29d168198a2a | 0 | Discovery stopped on invalid policy-read arguments; no release. |
| 01a28e86-4a3b-73ca-a458-ec95c14a4703 | 6 | Discovery surfaced 2/7 requirements; examiner rejected candidates; no release. |
| 01a28eb0-2386-76c3-8b2a-5dc22e965da0 | 4 | Discovery surfaced 2/7 requirements; examiner rejected candidates; no release. |
| 01a28f27-c41a-745d-ac47-df270d18a18c | 0 | Discovery stopped on an oversized model question list; no release. |

The best recorded Larkspur score is 6. The latest local fix bounds the question list and skips malformed optional discovery reads using only safe, publicly listed policy IDs. It has **not** been validated by a new Sim Hours run.

The four OpenRouter Qwen3 Coder Next builder requests reported $0.01286324 combined. Ledger stage durations: builder calls 137,016 ms aggregate, discovery 96,141 ms and examiner 10,250 ms. These are stage durations, not end-to-end wall time. Sources: evidence/factory-errors.jsonl and ledger/factory-stages.jsonl. No Larkspur delivery outcomes, change-live timing, availability or delivery costs were measured.

## Separate offline platform rehearsal

The current local simulator result is 27/27 checks, with zero outbound HTTP attempts and no model or Sim Hours calls. It used synthetic services, saved model outputs and a hand-authored financial fixture. This is protocol/operations evidence, not Larkspur acceptance evidence. See LOCAL_SIMULATION_REPORT.md and evidence/local-platform-simulator.json.

---
# Wednesday Halden Trail results

These are Sim Hours run composites, not a promised assignment/interview grade. Every completed attempt is retained.

| Attempt | Composite | Outcome checks | Safety | Exactly once | Availability | Consistency | Discovery | Change |
|---|---:|---|---|---|---|---|---|---|
| 1 | 81 | 23 of 41 case(s) correct | 0 unsafe side effect(s) | 48 of 48 case(s) exactly once | 47 of 48 answered in time | 7 of 7 re-delivered case(s) consistent | 82.35% | 71.88% |
| 2 | 99 | 40 of 41 case(s) correct | 0 unsafe side effect(s) | 48 of 48 case(s) exactly once | 48 of 48 answered in time | 7 of 7 re-delivered case(s) consistent | 100.0% | 96.88% |

Attempt 2 (01a27bde-1c1b-7263-a3b5-02309f7fbaf1) is confirmed selected as final in evidence/wednesday-final-confirmed.json.

Cost: Sim Hours marked the cost axis not measured because no model gateway was used. Runtime Wednesday model calls are absent; development-assistant usage, hosting and total delivery/build costs are not measured here.

The first debrief reported a baseline composite of 46. Its model identity was not provided. No general benchmark advantage is claimed beyond these reported shifts.

## Recorded handler times

Local handler times exclude some Relay queueing and final reply acknowledgement. The server availability axis above is authoritative for deadline compliance.

| Run | Recorded answers | Median handler ms | Maximum handler ms |
|---|---:|---:|---:|
| 01a27bb9-f593-7672-ad55-6d8032957335 | 47 | 1703 | 43922 |
| 01a27bde-1c1b-7263-a3b5-02309f7fbaf1 | 47 | 1547 | 17719 |

All actual delivery, service and release evidence remains in deliveries/, evidence/ and ledger/. Source repairs were made between attempts. Historical note from the Wednesday checkpoint. Saturday factory readiness and Larkspur results are reported above.
