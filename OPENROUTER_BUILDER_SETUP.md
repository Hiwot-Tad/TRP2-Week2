> Later local preparation supersedes resolved setup/retry blockers below: see [LOCAL_PREPARATION_COMPLETE.md](LOCAL_PREPARATION_COMPLETE.md). Original results and limitations remain historical evidence.

# OpenRouter builder configuration

Configured on 19 December 2026. No authenticated provider call has been made for this integration.

## Models

| Role | Exact model | Why selected |
|---|---|---|
| Primary builder (discovery, mold and implementation) | qwen/qwen3-coder-next | Coding-agent focus, non-thinking output, low listed token price. This is a candidate selection, not a demonstrated improvement on our challenge. |
| Backup builder | deepseek/deepseek-v3.2 | Different model family with reasoning/tool-use capabilities; reasoning is disabled for this JSON-building workflow to bound output and latency. |
| Independent examiner | gemini-3.5-flash-lite | Existing examiner retained; never replaced by a builder fallback. |

Public OpenRouter pages checked for selection:
- https://openrouter.ai/qwen/qwen3-coder-next ? displayed $0.12 input / $0.80 output per million tokens.
- https://openrouter.ai/deepseek/deepseek-v3.2 ? displayed $0.259 input / $0.80 output per million tokens; individual hosts differ.
- https://openrouter.ai/docs/guides/routing/provider-selection ? provider parameter support and maximum prices.

Prices and host availability can change. These public listings do not establish this account's successful access. Both models must still pass a separately approved real smoke test and complex-app examination.

## Where connected

The active local reusable-factory config, .state/factory.json, now selects the primary and backup above. It references the external C:/Users/Hp/.config/trp2/openrouter-week2.env file. Key contents were not read, printed, edited or copied. The public reproducible template is factory.openrouter.example.json. Existing free-tier practice configuration and Wednesday source/evidence were left unchanged.

harness/factory_models.py delegates only the OpenRouter builder role to harness/factory_openrouter.py. The examiner stays on its existing adapter. No Relay worker was started, and no Sim Hours action or GitHub publication occurred.

## Spending status

**Paid execution is disabled: paid_models.enabled=false and total_cap_usd=0.** The user has been asked to choose a cap; no paid call will run before that approval. The $3 available allowance has not been treated as authorization to spend it.

When a positive approved cap is configured (at most the stated $3 allowance), each HTTP attempt must reserve a conservative cost against a shared persistent SQLite budget before it starts. Reservations span orders and both builder models within that store; individual call budgets and the kill switch still apply. The request restricts provider prices to at most $0.30/M input and $1.20/M output with no per-request fee, and requires support for the JSON response parameter. No eligible host means failure, not a more expensive unbounded route.

Input estimation uses UTF-8 bytes, framing allowance and a 20% margin; output uses max_output_tokens. This is a conservative software guard, not a provider-enforced account billing guarantee. Different state databases, unrelated users of the same key, provider misreporting or an inaccurate bound can affect total account spend. Set an appropriate provider-side key credit limit before approving real calls. That account setting was not changed here.

Reported usage.cost is logged as reported cost. Missing billing data is unknown, not zero; its full reservation remains committed. A timeout/error likewise retains its reservation. A reported charge exceeding its reservation halts further paid reservations for review. No budget reset feature or credential value is exposed to generated applications.

## Fallback and records

At most one primary and one backup HTTP attempt per adapter invocation. Backup is used for transient HTTP 404/408/429/500/502/503/504, connection/timeouts, malformed completion JSON or truncated output. Authentication, payment and invalid-request failures stop rather than consume backup calls. Existing structured correction can make a further bounded adapter invocation within the unchanged per-order call budget.

A structurally valid but semantically wrong app still goes through the existing source repair and independent examiner; fallback does not waive any gate. Runtime business deliveries do not call OpenRouter by this change.

Each attempt records requested and returned model, backup use/reason, usage, provider cost or its absence, reservation, timing, and prompt/response hashes. Raw redacted completion receipts stay private. The HTTP bearer key is never written to those records.

## Verification

Executed with synthetic keys and mocked HTTP only:

```text
python -B -m unittest discover -s tests -p test_factory_openrouter.py -v
python -B -m unittest discover -s tests
```

17 new OpenRouter tests passed; full suite **153/153 passed**. Actual output: evidence/openrouter-builder-offline-tests.json.

Tests cover primary dispatch and JSON/price parameters, backup on outage/timeout/malformed JSON, two bad outputs, no fallback on authentication/payment/invalid requests, disabled spending, shared/remaining/persistent budgets, unknown billing, billing anomaly halt, unapproved returned model, order limits, examiner separation and invalid ceilings.

Remaining work: user-approved cap; account/key-limit confirmation; a small authorized live provider check; then, separately authorized complex-generation rehearsal. No claim of successful real OpenRouter build or client-scenario readiness is made.
