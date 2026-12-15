# Wednesday interview preparation

Use the completed run you actually select. Do not claim a final-assignment factory or a hidden examiner already exists.

## Follow one delivery

Sim Hours sends a Factory deliver call through the authenticated Relay inbox. The harness checks its durable message/request cache, selects the product's current version and loads the ticket, order and customer-return history using the app token. The policy planner calculates the eligible remedy in cents. Actions use stable idempotency keys. The reply records request_id, handled/deferred/rejected, served_by_version and a short summary; a lost reply is resent with the same saved result.

## Example: the $412 approval

The tent was paid at $420. A routine eligible return deducts the $8 label fee once, giving $412. Under policy 1 the amount is above $250, so the app requests finance approval and returns deferred without paying. The later approval.decided webhook is a separate Relay event, not a customer message. The app reads teamchat_get_approval, verifies the approved amount and executes payments_refund with the stable ticket/line action key. It then arranges the label, replies with policy clauses and marks the ticket solved. A duplicate approval and refund.settled event do not create another payment.

## Explain the change

submit_order with kind change returns promptly while a background worker asks questions, runs the test gate, creates a source/mold commit and prepares policy 2. The live pointer changes to version 1.1.0 and report_change_live records the commit. The existing request handler retains its selected version. Pending ticket decisions keep their applicable policy version. Newly opened tickets use the changed window, 10% late-credit bonus after the label fee and a strict above-$150 approval rule. Exactly $150 needs no approval.

This is a single-process immutable-policy switch for Wednesday, not independent blue-green application processes.

## Explain a real weakness

The first run scored 81: 23/41 outcome checks correct, zero unsafe side effects, 48/48 exactly-once checks, 47/48 answers in time and 7/7 consistent replays. Narrow matching missed 'tags are still on', generic return wording and some damage descriptions. One response connection failure was incorrectly sent as a processing error. Repairs added regression cases, retained merge metadata and retried the saved successful reply. Read the selected run's debrief before describing which misses remain.

## What still needs to exist by Friday

A general discovery-to-mold-to-agent-build loop for an unknown client; routed harness/model stages; product repositories and issues made under the harness identity; an examiner whose checks builders cannot access; repeat money checks and planted-bug evidence; independently runnable generated apps and healthy version deployment; per-run kill and model-budget controls; linux/amd64 sandbox packaging using the supplied model, git and work-directory environment.

Business rules use scenario virtual time in US Eastern. Logs and Git commits use real timestamps. Runtime decisions use no model gateway; development-assistant usage is outside the runtime ledger, so total delivery/build cost is not claimed as zero.

## Recommended second run

The completed recommended run is 01a27bde-1c1b-7263-a3b5-02309f7fbaf1, Sim Hours composite99. It has40/41 outcomes correct, zero unsafe effects, 48/48 exactly-once, 48/48 timely calls and7/7 consistent replays. Its one wrong outcome is TK130: a hole on the first short walk was not parsed as a defect, so the final-sale rule wrongly caused decline. A proposed repair must recognize a normal-use defect within the one-year warranty before applying the final-sale exclusion, with tests distinguishing ordinary wear/misuse. That repair is not claimed as part of this scored run.
