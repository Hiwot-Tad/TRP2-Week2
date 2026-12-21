# Relay reconnection recovery fix

19 December 2026. User approved local edits and mocked testing only; no worker restart, health check, live Relay request, scenario or paid model call was made.

The supplied traceback showed HTTP 503 during inbox polling, followed by a second HTTP 503 during reconnection escaping the error handler. The worker exited. Earlier health deliveries also showed a late/expired reply; this patch does not establish whether that delay was upstream, network or local transport.

Changes in harness/relay.py:
- Reuse a connection-retry helper for the initial polling client, all startup reply clients and polling reconnection.
- Retry transient HTTP 408/429/500/502/503/504 and network/timeout failures with increasing delays of 1, 2, 4, 8, then at most 10 seconds between retries. Connection requests still have their existing HTTP timeout. A continuing outage can therefore remain disconnected indefinitely until recovery or Ctrl+C.
- Do not retry authentication failures (401/403) as temporary outages.
- Log error type, HTTP status, reconnect purpose and delay; no raw exception text, authorization value or token.
- Close a failed initialization session. Respect Ctrl+C while startup/reconnection waits.
- Preserve the existing business-action/result caches, no automatic resumption of historical orders, and the prior duplicate-message fix.

Eight new tests in tests/test_relay_reconnect.py cover startup 503s, reply-pool initialization, failed reconnect followed by later polling, capped backoff, authentication failure, timeout recovery, Ctrl+C and safe error logging.

Commands executed:

```text
python -B -m unittest discover -s tests -p test_relay_reconnect.py -v
python -B -m unittest discover -s tests
```

Result: 8/8 recovery tests and 180/180 total regressions passed. Actual output: evidence/relay-reconnect-offline-tests-20261219T112306Z.json. git diff --check passed.

Remaining limitation: no live recovery has been tested. The code cannot make an unavailable Sim Hours service respond, guarantee a health deadline during an outage, or eliminate all MCP/protocol errors. The user must restart their local worker to load the changed code, then check health themselves or give explicit permission for live diagnostics. Starting a graded scenario still requires successful connection/contract validation.


## Startup readiness update

The latest local logs showed startup_reply failures (HTTP 503, ConnectionError and SSLError) before the new worker reached polling. The reusable worker now initializes two reply clients instead of six; legacy defaults remain unchanged. It prints a clear Relay ready marker only after initialization succeeds and displays safe HTTP/TLS reason codes during retries. TLS verification remains enabled. Three additional tests cover the reduced connection count, console readiness and secret-free certificate error classification. Full regression output is in evidence/relay-startup-offline-tests-20261219T112856Z.json. The existing worker must be restarted by the user to load this change. No live connection or health check was performed; remote/network availability remains unverified.


## Generic MCP error diagnostics

A RuntimeError with HTTP=None does not establish HTTP 503 or a server outage. Logging now distinguishes missing response IDs, numeric JSON-RPC codes, tool errors and a small allowlist of service error codes. Raw error messages and credentials are not logged. Four new tests verify these classifications and secret exclusion; full output is evidence/relay-mcp-diagnostics-20261219T114022Z.json. A user restart is needed to load diagnostic changes. The underlying live RuntimeError remains undiagnosed until its new reason is observed.
