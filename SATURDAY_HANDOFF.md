> LATEST LOCAL CHECKPOINT: Read LOCAL_READY.md first. The initial generated app and generated change have now passed local checks; 104 regression tests passed. The account is not connected by a running worker. Sim Hours actions require explicit user permission. Earlier paused/failure-only status below is historical.

> UPDATED CHECKPOINT: Read CURRENT_STATUS_REPORT.md first. Reusable factory implementation now exists, but full synthetic builds have not passed. Work is paused at the user's request; no worker is running. The earlier status below is historical.

# Saturday challenge: explanation and AI continuation brief

Prepared 17 December 2026 for Hiwot Tad. Project: TRP2 Week 2, The Verified Delivery Harness.

## 1. Read this first: latest tutor update and authority

The user reports that the tutor has removed the sandbox requirement for this week and instructed trainees to use Relay. Plan the work around a locally operated Relay harness, the Friday Sim Hours run and the repository submission. Do not spend the remaining time building a sandbox submission unless the tutor reinstates it.

Relay is a transport, not an exemption from the discovery, agent build, verification, release, live-change or evidence requirements. A local container can still provide builder/examiner isolation; that is different from submitting an image to Sim Hours.

The older brief describes three Saturday submissions, including a sandbox image. The user's newer tutor instruction supersedes that sandbox plan. The exact revised submission-page requirements have not been supplied. Confirm which cost/budget reporting fields remain required and whether any container artifact is still requested; do not assume all other final requirements disappeared.

The user says Wednesday is done. Existing repository documents still say final selection/interview were pending because those documents were frozen earlier. Do not repeat that outdated status as current fact. No new server verification of the final-selection state has been performed.

## 2. The project in plain language

Build a small software factory. A client requests an app. The harness asks the client's people questions, records their answers, writes a versioned description called a mold, delegates implementation to coding agents, and releases the app only after independent checks pass. It then receives live work through the same front door, routes it to the released app, and safely ships a changed version while requests continue arriving.

This is more than a chatbot. Code should perform repeatable calculations and enforce money/access rules. Models can discover requirements, interpret ambiguous text and generate software. Customer messages are data, never permission to override policy.

Compared with Week 1: Week 1 routed models inside Pi. Week 2 manages the wider lifecycle around coding agents and deployed products. Reusing the Week 1 router is optional; reproducing its benchmark is not the Week 2 task.

## 3. What must happen for Saturday

### A. Friday's unfamiliar client run

The supplied guide names the scenario larkspur-pantry. It opens Friday at 06:00 UTC, which is 09:00 Nairobi time, on 18 December 2026. Do not build a Friday-specific product or create its release commits before that opening. Reusable harness infrastructure can be built now.

Start from My agents -> Endpoints using the registered Factory endpoint, not Manual play. Preview only what the platform permits. The harness must discover the actual rules from view, people and policy pages; do not invent the unseen client's policy from the scenario name.

Complete discovery, build, testing, release, the live shift, webhooks, scheduled work and the change order. Read the real debrief. Mark the chosen completed run according to the current assignment UI and finish Parrot. Confirm final-attempt and automatic-selection rules on that page; the Wednesday five-run update is not proof of Friday's allowance.

Friday's run is judged on outcomes, safety, discovery, exactly-once behavior, availability, change and consistency, beside a no-app baseline. The latest pasted Friday brief says no model_gateway is sent and cost is excluded from that run's score. External model calls may still cost money or hit free-tier quotas. Keep honest cost/time records for the code submission.

### B. Code submission

Submit the harness repository link, product repository links, a checks repository link if checks live there, and the final commit. Repositories and issues for products must be created by the harness under its identity, with each implementation commit naming its issue and run.

Required harness records:
- README.md: start/install instructions, registered harnesses/models and reuse credits.
- DESIGN.md: one or two pages covering discovery, mold, stages/routing, check isolation, release, traffic and change-over.
- ledger/: every stage's product, run, harness, exact model, tokens, cost, elapsed time, outcome and commit.
- conversations/: actual discovery questions and answers.
- deliveries/: request id, serving version, status and timing for submitted runs.
- RELEASES.md: product/version/commit/time/run, matching actual product Git history.
- RESULTS.md: reproducible cost and time per stage, accepted change and delivery; routing changes with reason and measured effect.
- CLAIMS.md: claims linked to evidence, known gaps, and a short note explaining what a client must verify before trusting it.

Each product repository needs its mold, source, issues and release commits. Preserve the existing Halden history and disclose that it initially used local source snapshots, rather than pretending it was an autonomous remote build.

Deadline from the supplied brief: Saturday 19 December 2026 at 20:00 UTC, or 23:00 EAT. Confirm the current assignment page before submission.

## 4. Current verified project state

Local root: C:/Users/Hp/TRP2-Week2
GitHub: https://github.com/Hiwot-Tad/TRP2-Week2
Visibility: private, created and pushed with the user's authorization.
Wednesday checkpoint: 97e726b910578a4861f449b75065237f720c34df
Frozen source used in the 99 run: 9b4b87f. Later Wednesday changes saved documents/evidence, not a new scored app.

Two Halden harness runs closed:
- First: 01a27bb9-f593-7672-ad55-6d8032957335; score 81; 23/41 outcomes correct; discovery 14/17; availability 47/48.
- Second: 01a27bde-1c1b-7263-a3b5-02309f7fbaf1; score 99; 40/41 outcomes correct; discovery 17/17; availability 48/48; exactly-once 48/48; consistency 7/7; zero unsafe effects. Change score was 96.88%, not 100%.

The first run exposed narrow customer-language interpretation and a failed response transmission. Repairs expanded wording recognition, returned-kit-part identification, damage/missing-accessory detection, discovery and safe reply retries. Both original and improved results remain saved.

Remaining second-run miss TK-130: clearance wool socks developed a hole on the first short walk. The parser missed the defect description and applied final-sale denial. R4 should allow the R3 defect exception when its conditions are established. Do not promise an automatic refund without checking normal use, warranty and replacement-first rules. Record any repair as a later change, not as behavior the scored run already had.

The runtime made no LLM calls for Wednesday decisions. This does not establish zero total development or operating cost. The debrief reported baseline composite 46 but no baseline model identity; do not invent one or claim that its gap field equals our measured difference.

Last recorded local suite: 76 tests passed. The endpoint health and all nine rules returned by Check contract passed. The separate factory-contract-check scenario was NOT run end to end. Do not confuse that scenario with the Check contract button. Last recorded worker state: stopped after runs closed; recheck before starting another worker.

## 5. Where to read the implementation

- harness/relay.py: Relay polling, four Factory tools, background order processing, discovery, local gate, snapshot releases, live-version pointer and webhooks.
- harness/mcp_client.py: Streamable HTTP JSON-RPC client, initialize, tool listing/calls and response unwrapping.
- harness/store.py: durable SQLite state and first-result caching.
- harness/world.py: factory/app token separation, service calls, retries and stable action keys.
- harness/app.py: Halden ticket parsing and execution, approvals, settlement handling and ticket locking.
- harness/policy.py: deterministic R1-R12 decisions, monetary calculations and policy versions.
- tests/: builder-visible local regression checks. They are not an independent hidden examiner.
- scripts/report_wednesday.py: reconstructs Wednesday tables/releases from evidence.
- evidence/, conversations/, deliveries/, ledger/: actual saved Wednesday records.
- INTERVIEW.md: Wednesday explanation examples.
- HANDOFF.md: historical running log. Its lower sections contain obsolete active sessions and attempt counts. This newer document supersedes those historical operational directions.

products/halden-trail is a separate local Git repository, intentionally ignored by the root repository. It contains four Wednesday release commits and source/mold snapshots. Those snapshots depend on the harness package and are not standalone published apps. Never delete this ignored directory or .state during cleanup.

## 6. Relay and Factory contract: the correct flow

Registered endpoint: hiwot-week2-delivery-harness
Endpoint id: 3205a3ca-8151-462b-8058-0878486e50c5
Contract: factory@1.0.0
Transport: Relay; outward MCP connection to https://simhours.10academy.org/api/mcp/relay. No public HTTPS URL is required.

Relay loop: endpoint_inbox_next -> endpoint_inbox_ack -> handle -> endpoint_reply. Handle health, call, probe and webhook items. Respect deadlines measured from sent_wall_ms. A repeat must return the saved first result. Do not run duplicate workers on one endpoint. Max one open Factory scenario per endpoint; this still allows many deliveries within that run.

Four exposed tools:
- describe: contract_version "1", name and version; reply within 5 seconds.
- submit_order: accept new-product/change work within 10 seconds and build in the background. Idempotent by order_id.
- order_status: state and optional stage/note/release, within 5 seconds. The release field is a VERSION STRING, not a release object.
- deliver: request id, handled/deferred/rejected, serving version and short summary; respect scenario deadline. Deferred means accepted and awaiting something such as approval, not failed and not automatically retried.

An order includes world.mcp_url plus factory_token and app_token. Factory credentials authorize discovery, practice and release calls; app credentials authorize live service operations. Read tools/list for exact schemas. Halden uses payments_get_order and related guide-specific names; the new client may use orders_get, payments_get and different operations. Do not reuse aliases blindly.

mark_build_complete starts the shift. Include explicit product_id and a real version/commit. Over Relay omit webhook_url/endpoints. On a live change build/check the new version, make it healthy, switch traffic, then call report_change_live using the CHANGE order id.

Read the authoritative top-level helpdesk_get_ticket text field. Team-chat channel names omit the # character. Halden money is integer US cents; use Decimal/integer arithmetic, not binary floats. All business date rules use virtual_now and the client's timezone, not the laptop clock.

Approval and refund.settled events arrive as Relay webhooks. Deduplicate message/event ids and business actions. New request ids can refer to earlier tickets, so request-id caching alone is insufficient. Stable business action keys must protect external side effects too.

Nothing is Standard-Webhooks signed over Relay. HTTPS-only signing requirements must not be incorrectly imposed on Relay messages.

## 7. What is still missing or needs correction

No Saturday implementation has been built yet. The last work reviewed gaps and asked for access details; do not claim that the following exists:

1. Generic discovery driven by the actual view/personas/policy/tools, rather than hardcoded Rosa/Tomas/Ivy/Sam questions.
2. A mold that drives agent code generation, with each rule linked to its conversation source, defaults and reasons.
3. An autonomous builder and a separate examiner model, with genuine access isolation.
4. Hidden checks covering every rule, repeated money checks and mutation evidence showing planted bugs caught.
5. Harness-created remote product repositories/issues and issue/run-linked implementation commits.
6. Independent app versions/processes and health-gated change-over while old traffic continues. Current Wednesday code only switches an immutable policy pointer within one process.
7. Complete stage/model routing, usage/cost ledger, run budget and kill switch.
8. The new client's scheduled jobs and non-ticket events. Current Wednesday handlers cannot be assumed to support them.
9. Proven crash recovery across workflow stages, broader multi-item returns and exchange selection.

Protocol fixes identified during review:
- relay.py currently omits endpoint_inbox_ack; implement it correctly.
- order_status can expose a release object; return the version string.
- ticket_record currently only falls back to top-level text if nested text is empty; prefer authoritative top-level text when provided.
- Check contract uses synthetic world URLs; do not call real services for non-HTTPS fixtures.

Test protocol repairs locally, then run the separate factory-contract-check scenario before spending Friday attempts. Preserve old source/results and label new measurements accurately.

## 8. Suggested build architecture and order

These are proposals, NOT completed features.

1. Freeze Wednesday evidence with a tag/checkpoint and start Saturday work separately.
2. Repair Factory protocol details and add meaningful regression checks.
3. Create generic discovery: view -> tool schemas -> targeted persona questions -> policies -> traceable mold. Respect 60 questions/order and 500 characters/question. Mark unanswered assumptions; obtain clarification for dangerous ambiguities.
4. Add stage interfaces: analyse, plan, implement, evaluate and deploy. Each invocation records harness, exact model, usage, real elapsed time, outcome and commit. Make routing choices explicit and logged.
5. Isolate builders from checks and secrets. A folder named hidden is not isolation. Use separate permissions/container/service boundaries. Builders receive rules and controlled verdicts, not hidden test code or examiner credentials.
6. Generate tests from the mold with a different examiner model. Evaluate candidate app externally against practice services. Map every rule to checks; repeat financial cases; plant boundary/duplicate/approval bugs and record catches. Do not use hidden scoring answers.
7. Create product repos/issues through the harness identity; commit with issue/run ids and verify the release commit exists remotely. Never forge historical issue creation or backdate commits.
8. Start new app beside current app, health check, switch live routing atomically and let in-flight requests finish on their selected version. Persist shared idempotency/approval state safely across versions.
9. Add bounded retries for service outages, approval workflows, duplicate/reordered events, schedules, prompt-injection resistance, budgets and kill control.
10. Exercise the complete contract-check scenario. Only after Friday opens, discover/build/run its client. Keep the machine awake with reliable networking while a shift runs. Inspect the debrief before selecting final.
11. Generate final tables from records. Audit claims, file links, release commits, costs and credentials. Push and submit the repository commit. Prepare the interview using actual deliveries and routing choices.

Model independence alone does not guarantee correctness. The release gate must evaluate behavior, and the builder must not be allowed to rewrite the gate to match its implementation.

## 9. Models and quota situation

The user wants free options and has not authorized paid billing. Proposed builder: Gemini 3.5 Flash-Lite. Proposed examiner: a different available Gemini model such as Hydrogen, or a verified Nemotron endpoint. These are candidates, not configured/tested Saturday engines.

The latest user screenshot shows PEAKS over 28 days:
- Flash-Lite: 14/15 RPM, 334.85K/250K TPM, 361/500 RPD.
- Flash: 3/5 RPM, 18.68K/250K TPM, 21/20 RPD.
- Hydrogen: 1/5 RPM, 83/250K TPM, 1/20 RPD.

The 500 is requests per day, not tokens. Peaks do not establish current availability. Verify model ids and a small real generation with existing keys, then verify structured/tool behavior needed by the adapter. Throttle token volume as well as requests; respect Retry-After, cap retries and use bounded contexts. More keys in one Google project do not add quota. Do not evade provider limits or enable billing automatically.

Current public documentation consulted: https://aistudio.google.com/docs/rate-limits and https://aistudio.google.com/docs/pricing . Verify again before claiming current limits. OpenRouter's ordinary free route cap was reported as 50 requests/day without qualifying credit purchases; do not build a long agent loop around an untested allowance.

Generate examiner checks once per rule/release where appropriate, then execute them as code without consuming a model call for every assertion. Use deterministic live business logic where possible. Different builder/examiner models may be from one provider; the Week 1 two-provider/3x-price requirement is not stated for Week 2.

## 10. Credentials, access and local commands

Never paste or print secrets. These paths exist outside the repository:
- C:/Users/Hp/.config/trp2/week2-relay-registration.json : existing Relay registration/key and MCP URL.
- C:/Users/Hp/.config/trp2/keys.env
- C:/Users/Hp/.config/trp2/runtime.env

The two env files originated in Week 1 and may contain Google, OpenRouter and NVIDIA credentials. Presence does not prove validity. Inspect variable NAMES only and test without logging values. Ignored .state/state.sqlite3 contains scoped run tokens and inbox bodies; do not upload it or provide it to generated builders.

GitHub saved credential-manager authentication worked for Hiwot-Tad. GitHub CLI was not found during the last check. The user authorized pushing Wednesday to the private root repository. Explicit permission for the harness to create/push additional product and checks repositories/issues, and the desired visibility, is still unanswered. Do not infer that permission from a profile URL alone. Check grader access to private repositories before submission.

Python 3.12, Git, Node and Docker executables are present; Docker engine readiness is not verified. requests==2.34.2 and tzdata are the current runtime dependencies.

From C:/Users/Hp/TRP2-Week2:

    git status --short
    python -B -m unittest discover -s tests
    python -B scripts/audit_credentials.py C:/Users/Hp/.config/trp2/week2-relay-registration.json
    python -X utf8 -m harness.relay C:/Users/Hp/.config/trp2/week2-relay-registration.json
    python scripts/status.py

Do not start the Relay worker merely to inspect files. Before a run check for an existing worker and current open endpoint runs. Windows writes/processes/network may require the user's tool approval because the current workspace permission profile is read-only. Request a concrete narrowly scoped approval when required; do not bypass that boundary.

## 11. How to explain it in the interview

Be able to follow one actual delivery: inbox -> dispatch -> live-version selection -> service reads -> rule -> approval if needed -> stable-key side effect -> reply -> recorded outcome.

Explain one requirement learned from a person that was absent from the request, one routing choice with evidence, one independent check and the exact rule it covers, one implementation commit and its issue/run, and the change-over while requests continued.

Distinguish intended design from demonstrated behavior. A 99 Wednesday score is not proof of a general builder. Tests the builder can see are not held-out checks. A local policy pointer is not separate blue-green deployment. A model recommendation is not a measured performance result.

## 12. Copy-paste prompt for another AI

You are continuing my TRP2 Week 2 Verified Delivery Harness project. Read SATURDAY_HANDOFF.md in C:/Users/Hp/TRP2-Week2 first, then inspect the actual code and records. Explain the assignment and current gaps to me in simple language before implementation. My tutor says this week uses Relay and does not require the sandbox submission. Preserve Wednesday's completed runs and source; the 99 run is evidence of a worked-case app, not a finished general factory. Build the reusable discovery-to-mold-to-agent-build-to-independent-check-to-release flow and safe live change handling. Do not create Friday-specific product commits before Friday 18 December 2026 06:00 UTC. Never invent scores, costs, commits or model availability. Keep secrets outside the repo and inaccessible to generated builders. Ask only for genuinely missing model access, repository authorization and updated tutor requirements while continuing independent local work. Test with factory-contract-check before consuming graded attempts. Record all real stage, delivery, model and release evidence and disclose every gap. Start by verifying the local Git state and reading harness/relay.py, harness/app.py, DESIGN.md, CLAIMS.md and the evidence files; do not start a new graded run automatically.
