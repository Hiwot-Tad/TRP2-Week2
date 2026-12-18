# Wednesday harness design

The front door uses authenticated outbound Streamable HTTP MCP to Sim Hours Relay. Its inbox carries Factory calls, health/probe requests and app webhooks. The worker dispatches describe, submit_order, order_status and deliver. Relay authentication and webhook verification are platform responsibilities in this transport; this application does not claim an HTTPS signature verifier.

SQLite stores first replies by Relay message ID, orders by run/order, deliveries by run/request and business state by run/ticket. A transport retry with a new timestamp is still a duplicate, not an authentication failure. Per-ticket locks serialize concurrent work. Stable service idempotency keys protect the external effect even if the process crashes before saving a local receipt.

Factory tokens are used for questions, practice services and release notifications. App tokens are used for live helpdesk, payments and team-chat services. Tokens remain in ignored local state and an external Relay registration file. Every live action is recorded without authentication headers.

The Wednesday app is a deterministic policy planner plus a conservative text normalizer and execution state machine. Amounts use Decimal and service amounts use integer cents. US Eastern dates derive from scenario virtual time. A pending financial action retains its policy version, amount, item scope and approval identifier. Approval decisions are verified with teamchat_get_approval before money moves. Refund settlements acknowledge the existing payment and never create a second one.

The initial release and the scheduled policy change run the local test gate and create actual source/mold snapshot commits in the local product repository. Each product has an immutable policy version selected through an atomic live pointer. Already-running handlers retain their selected version. report_change_live records the new release. This is a single-process version switch, not separate blue-green application processes.

## Scope and remaining final work

Wednesday permits standing up a known app rather than a general agent factory. Here the coding assistant authored the implementation; the harness snapshots and runs it. Tests are accessible to the builder and are not independent hidden examiner checks. Autonomous stage/model routing, product issues and remote identity, isolated checks, mutation evidence, sandbox packaging and the unknown Friday app remain unfinished. Customer-language interpretation is heuristic; observed misses are retained in the run evidence.
