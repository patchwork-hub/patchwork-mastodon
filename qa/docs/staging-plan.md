# Loopsider staging verification plan

The gem's local rehearsals exercise the feature cases using disposable data. Staging verifies the approved build, its configuration and real integrations. No staging access was used for the local run.

## 1. Confirm access and the candidate

- Get the staging HTTPS origin, VPN or network access if needed, a named operator with Rails runner access, and the release approver and approval time. Keep credentials in the team's secret manager.
- Agree on a window, synthetic account prefix, controlled peer, test inbox, devices and enabled identity providers. Confirm staging has isolated PostgreSQL, Redis, media storage and search. Confirm no test email or post will reach real users.
- Record the full deployed host commit including the intended local fixes, Mastodon 4.7.7 and the approved gem tag. The current checkout has local edits and the lockfile points to a branch. The gem's staging verifier requires a Git tag such as `v4.7.7.1` and a matching locked revision. Verify the approved tag exists and resolves to the intended code before scheduling. The current branch pin alone cannot pass this gate.

## 2. Verify the running build

Use the pinned gem's `docs/internal/mastodon-upgrade/staging-checks.md` and `script/staging` scripts. Record the approval in a private deployment file. Once the operator has deployed the approved build and restarted web and Sidekiq, capture `deployed_revision.rb` output within 24 hours of testing. Confirm the version, commit, tag, domain, installed overrides, zero pending migrations, workers, TLS, streaming and search health. Stop on identity mismatch.

## 3. Run the 16 deployment checks

Create three temporary accounts with `smoke_accounts.rb` in ordinary staging mode. Keep the account file private. Run `run_smoke_checks.rb` from the release checkout with the deployment, revision and account files. Exercise web and app sign-in, posting, edits, drafts, duplicate submission, local-only visibility, three feeds, three search types, partial hashtags, quote visibility and admin permissions. Record each result and any feature disabled by tenant configuration.

Keep the privileged live API rehearsal on loopback. It includes account suspension and deletion. Never use the live-api option or the search rebuild scripts on staging.

## 4. Check deployed integrations

| Area                    | Evidence needed                                                                                                                                                                                                                                                                    |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Authentication and mail | Verify registration, confirmation, password reset, 2FA and enabled SSO or directory login using the test inbox. Verify channel-specific login and feeds where enabled.                                                                                                             |
| Federation              | With an approved test peer, resolve bare account addresses in both directions, follow, exchange posts, replies and boosts, edit and delete. Confirm public delivery before and after local-only checks. Inspect the peer and job queues for leaked content and pagination retries. |
| Search and filtering    | Confirm indexing latency, filtered account and post exclusion, multilingual and partial hashtags on the deployed backend. Use synthetic records only.                                                                                                                              |
| Clients                 | Exercise the deployed composer, media descriptions, federation toggle and accessibility. Check app push delivery and deep links on physical iOS and Android devices using test providers.                                                                                          |
| Release-specific checks | Run the team's approved regression list for this release. Confirm the intended disabled HEIF behavior with the product owner. No staging access is needed to reproduce the two pending media failures.                                                                             |

## 5. Close out

Remove test accounts and content with the matching cleanup script, verify cleanup on both hosts and inspect retry queues. Keep only redacted results, timestamps, environment identity and issue references. Record each pass, failure, blocker or approved exception. Withhold sign-off for a mismatched build, privacy failure, unresolved required check or failed cleanup. Staging sign-off does not authorize production changes.
