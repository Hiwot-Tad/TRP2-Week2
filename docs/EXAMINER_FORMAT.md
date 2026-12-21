# Independent examiner case format

The examiner produces a JSON object with rule_ids and tests. Hidden cases stay in the host examiner store and are not mounted in candidate containers or sent to the builder.

Each suite declares rule_ids and workflow_ids. Each case has id, rule_ids, workflow_ids, events, fixtures, observable required_calls and/or forbidden_tools, and optional repeat, money_moving, expected_statuses, ordered_calls, state_assertions and event_assertions.

- A required call can be an object with tool, optional argument subset and exact count (default 1), or a tool-name string meaning exactly one observed call. Shorthand does not remove the assertion.
- repeat is an integer from 1 to 5. Financial effects require at least two repeats, even if the model incorrectly labels money_moving false.
- expected_statuses can cover one cycle of events or explicitly every invocation across repeats. Other lengths are rejected. Every explicit expected status is compared.
- event_assertions specify event_index, optional repeat_index (default first cycle), forbidden_tools and/or required_calls for effects emitted during that event. Approval tests must demonstrate no payment before approval, not merely correct final totals.
- ordered_calls is checked against the observed service-call sequence. state_assertions compare exact durable application state under the test namespace. Both are observable checks; neither proves unasserted behavior.
- Every workflow must be linked to a test using one of its declared trigger kinds and a source rule. Every declared workflow operation must be asserted; multi-operation workflows need an ordered-call assertion.
- Fixtures return simulated service responses. Idempotency keys cache successful external effects. The app must still preserve its workflow state and use business-stable keys.
- Before generation proceeds, the builder's implementation_plan must enumerate all mold workflows, match their exact triggers and ordered service tools, and name functions present in the source. This is a completeness check only; the black-box gate remains the release authority.
- Failure reports distinguish invalid arguments, unsupported tools, absent or argument-mismatched fixture coverage, runtime errors, missing calls, unexpected statuses, action ordering and state transitions. A schema-valid unmatched call remains a failure with uncertainty; a proposed fixture is not activated automatically.

Observed engineering corrections are retained in the failure records: an earlier evaluator compared a flattened repeat-status list with one cycle, and another did not support the examiner's tool-name shorthand. These were runner-format bugs; case truth was not rewritten to match candidate code.

A passing suite proves only its asserted cases. Rule-ID coverage alone is not a proof of adequate boundaries, realistic fixtures or general correctness.
