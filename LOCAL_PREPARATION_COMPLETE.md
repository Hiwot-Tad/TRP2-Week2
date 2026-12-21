> Latest publishing test passed: the harness created its public test repository and issue, pushed its checked fixture and verified the remote commit. Evidence: evidence/harness-publishing-retry-20261219T110157Z.json. Earlier failures below are preserved historical results.

# Local preparation complete ? awaiting Sim Hours permission

19 December 2026. This is readiness for official connection/contract checks, not a claim that Larkspur's business outcomes are proven.

## Completed

- Enabled the user-approved **$3 total OpenRouter cap**, shared across the primary and backup through the persistent model budget. No billing account, top-up or additional provider route was enabled.
- Fixed the cached-result/active-worker retry race. A completed message is replied to again instead of silently dropped. An unfinished operation is not dispatched again. An empty cached result is also recognized.
- Added three deterministic retry-boundary tests and a startup-history preservation test. The current reusable worker defaults to not resuming historical unfinished orders. The old Wednesday records remain untouched.
- Verified real generation through **qwen/qwen3-coder-next** and **deepseek/deepseek-v3.2**, using the harness's full builder prompt. Both tiny generated echo apps passed source validation and local isolated execution, including rejecting an unknown event. This is not evidence of a complete complex client application.
- Verified a real, free-tier **gemini-3.5-flash-lite** JSON response for the examiner. This is a connection check, not a full freshly generated examiner suite.
- Reran the unchanged offline platform checks after the retry fix: **27/27 passed**, **zero network requests** in that simulator. It exercised saved model fixtures and a hand-authored financial fixture; it did not build Larkspur or consult new models.
- Final regression suite: **172/172 passed**. Local environment preflight passed with Docker access.
- At the time of this preparation report, the dedicated Robseeeee token was identity-verified but repository creation and push had not yet been tested. The later successful publishing test below supersedes that status.

## Later publishing verification

The statement above reflects the status at the time of the original preparation report and is superseded by the later harness-driven test recorded in [HARNESS_PUBLICATION_TEST.md](HARNESS_PUBLICATION_TEST.md) and `evidence/harness-publishing-retry-20261219T110157Z.json`. The harness subsequently created a public synthetic repository and issue, pushed a commit, and verified the remote SHA. This confirms the tested token and publishing path; it does not prove a full Larkspur product build or release.

## Paid usage

Four OpenRouter requests reported **$0.00065184** combined. This amount is retained in the same persistent paid budget the future worker uses; it is not reset by this preparation. Conservative committed budget equals reported budget for these completed requests.

The first abbreviated backup smoke copied the schema placeholder into app_source and failed Python syntax validation. That failed result remains in evidence/provider-smoke-20261219T102953Z.json. The later test used the real full builder prompt; both models generated and ran valid source on their first attempt. No failed response was edited into passing source.

## Evidence

- evidence/local-ready-for-contract-check.json ? current configuration, environment preflight and budget summary.
- evidence/final-local-regressions-20261219T103439Z.json ? final 172-test output.
- evidence/after-retry-fix-20261219T102901Z-platform.json and its matching .log ? 27-check offline replay.
- evidence/builder-runtime-check-20261219T103202Z.json ? real builder requests, observed outputs, timing, usage and cost.
- evidence/provider-smoke-20261219T102953Z.json ? original short checks, including the failed backup response and passing examiner response.
- evidence/github-dedicated-adapter-check.json ? read-only verified publishing identity.
- PREFLIGHT_REPORT.md and evidence/preflight-* ? earlier failed preflight and retry reproduction preserved.
- COMPLEX_SCENARIO_REPORT.md and original complex evidence ? earlier unreleased complex-generation failure preserved; it has not been rerun.

The first restricted-shell environment check could not access the Docker engine and reported runtime_image=false. Repeating it with authorized local Docker access passed. This was an execution-permission issue, not a missing runtime image. The final captured environment check is in local-ready-for-contract-check.json.

## Remaining limits

The actual client's business rules/service responses, the real Sim Hours endpoint deadlines, complete complex generation and independent examination, and pending workflows through a real policy change remain unproven. The model pool has passed tiny real-generation checks, not a complete unfamiliar-client build. Do not interpret 27 local replay passes as a Friday grade.

## Next permission boundary

No Relay worker has been started and no Sim Hours request, check, run or submission was made during this preparation. Request permission to connect the Relay worker and run Check health and Check contract first. Factory contract-check practice and the graded Larkspur run remain separate actions requiring explicit permission.

For reference only, the prepared worker command is:

```powershell
python -X utf8 -m harness.factory_relay C:/Users/Hp/.config/trp2/week2-relay-registration.json .state/factory.json
```

Do not execute that command before the user's permission to connect.
