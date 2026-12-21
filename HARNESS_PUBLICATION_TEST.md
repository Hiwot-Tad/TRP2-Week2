# Harness automatic publication test ? blocked by GitHub permissions

19 December 2026.

## What actually ran

The actual Pipeline.build path and unchanged Repositories implementation handled a synthetic office-log product. Local discovery and previously saved app/examiner outputs supplied deterministic fixtures; no fresh model generation is claimed. The real isolated runtime, source validation, five black-box cases, no-op mutation, health check, repository preparation and GitHub publishing branch were exercised. No manual git push was issued outside the harness. No Sim Hours action or paid model call was made.

Product identifier: publishing-check-20261219t104310z.

## Observed result

- The baseline examiner passed all five cases.
- The no-op mutant was rejected; the mutation gate passed.
- The pipeline reached its deploy/commit stage automatically.
- The dedicated GitHub token authenticated as Robseeeee (HTTP 200).
- The target test repository did not exist (GET returned 404).
- The harness called POST https://api.github.com/user/repos itself.
- GitHub rejected creation with **HTTP 403**, message **Resource not accessible by personal access token**.
- GitHub's permission header listed administration=write; repository_creation=write as accepted alternatives.
- No repository, issue or remote commit was created. Push was not reached. The harness did not issue a successful release.

Evidence: evidence/harness-github-publication-20261219T104310Z.json. Private working artifacts: .state/github-publish-check/20261219T104310Z.

## Meaning

This verifies that the harness reaches publishing automatically after its gates. It does not verify successful automatic publishing: the current token cannot perform the repository-creation request. The earlier read-only identity success was not proof of write permissions.

Do not start a graded run that requires publication with this token unchanged. Do not bypass the publication requirement, switch to the old account's credentials, or manually pre-create a client repository and describe it as harness-created.

## User action

While signed into Robseeeee, open Settings > Developer settings > Personal access tokens > Fine-grained tokens and edit the dedicated token. Confirm resource owner Robseeeee and repository access covering future product repositories (All repositories for this dedicated automation account). Grant Repository creation write, or Administration repository write if creation is not offered. Contents write is needed for push, and Issues write for issues. Save the updated permissions. If a replacement token is generated, replace only GITHUB_TOKEN in the external github-harness.env file; never put it in chat or Git.

GitHub documents repository creation as requiring either Administration write or Repository creation write: https://docs.github.com/en/rest/repos/repos#create-a-repository-for-the-authenticated-user.

After the user updates permissions, rerun this same harness-driven publication check. A successful later attempt must retain this failed evidence separately and verify the remote commit SHA.


## Publishing verified after token update ? 19 December 2026

The harness's own Repositories.prepare/commit methods automatically created the public synthetic test repository, opened issue 1, pushed commit f37bbf3d1443e76e5bd8d595d898ec2eefac5b5b, and verified its remote SHA. Repository: https://github.com/Robseeeee/trp2-product-publishing-check-20261219t104310z. Evidence: evidence/harness-publishing-retry-20261219T110157Z.json. This resolves the earlier 403 blocker for the tested account/token and publishing path. The synthetic app had previously passed its checks; this retry used no model calls or Sim Hours access. Original failed attempts remain preserved. Full Larkspur behavior is still unverified.
