> Latest publishing test passed: the harness created its public test repository and issue, pushed its checked fixture and verified the remote commit. Evidence: evidence/harness-publishing-retry-20261219T110157Z.json. Earlier failures below are preserved historical results.

> Later local preparation supersedes resolved setup/retry blockers below: see [LOCAL_PREPARATION_COMPLETE.md](LOCAL_PREPARATION_COMPLETE.md). Original results and limitations remain historical evidence.

# Dedicated GitHub publishing setup

Configured on 19 December 2026 for **Robseeeee** (https://github.com/Robseeeee).

## Completed

- The saved external token authenticated successfully through GET https://api.github.com/user. The account login matches the saved owner exactly (case-insensitive check).
- The active local .state/factory.json sets github.enabled=true, owner=Robseeeee, private=false, and credentials_file=C:/Users/Hp/.config/trp2/github-harness.env. Required remote publication remains enabled.
- GitHub REST calls load only that dedicated file. They no longer use the old account's git credential fill result.
- Git push and remote-SHA verification use the same file through a per-command Git credential helper. Inherited credential managers are reset for these commands. The helper responds only for HTTPS github.com repositories under Robseeeee/trp2-product-*.
- Tokens are absent from Git arguments, repository URLs, local Git configuration and generated app mounts. The token is included in the host record redaction list, not the model-key dictionary.
- New product commits use the authenticated account's GitHub noreply identity. The main harness repository and global Git credentials were not migrated or changed.
- Existing private repositories are not made public automatically; a visibility mismatch stops the operation. New product repositories are configured public as requested.

## Verification

Real read-only checks:
- evidence/github-identity-check.json: saved token identity.
- evidence/github-dedicated-adapter-check.json: identity through the new adapter; confirmed account Robseeeee; zero repositories/issues/pushes.

Offline commands actually executed:

```text
python -B -m unittest discover -s tests -p test_github_publishing.py -v
python -B -m unittest discover -s tests
```

**15 new publishing tests passed; 168 full regression tests passed.** Actual command output: evidence/github-publishing-offline-tests.json.

Tests include owner mismatch/missing-token refusal, dedicated API headers, redirect refusal on identity check, independent Git helper selection, no token in command/environment arguments, real local Git credential-protocol integration with a synthetic token, namespace restrictions, public repository/issue creation requests (mocked), commit identity, verified push destination/SHA (mocked), and visibility mismatch refusal.

Changed source: harness/github_auth.py, harness/factory_repos.py, harness/factory_config.py, harness/factory_relay.py. Tests: tests/test_github_publishing.py. The public factory.openrouter.example.json demonstrates the new identity with publication disabled until explicitly configured by whoever uses the template; the active local configuration is enabled.

## Remaining verification

Identity authentication does not prove repository creation, Contents write or Issues write permissions. No real repository or issue was created and no code was pushed in this setup. A later explicitly approved publishing test or real authorized build must verify these writes. If GitHub refuses them, inspect the dedicated token's resource owner, future-repository access, repository creation/administration, Contents write and Issues write permissions. Do not paste the token into chat or into a repository.

The harness is still not cleared for the graded scenario: OpenRouter spending remains disabled at $0, and the offline duplicate-message race recorded in PREFLIGHT_REPORT.md is not fixed. No Relay worker or Sim Hours check/run was started here.

References for the implementation:
- https://docs.github.com/en/rest/users/users#get-the-authenticated-user
- https://git-scm.com/docs/gitcredentials
