# Loopsider regression · 29 December 2026

**Post-Vite run · 07:17–07:42 local time.** All 20 steps passed in one invocation of `qa/scripts/qa all` with exit code 0. Both servers passed health checks after the run and both retry queues were empty.

Run `qa/scripts/qa all` from the [local setup](../README.md). The [previous findings](loopsider-4.7.7.1.md) describe the original failures. The local [step results](../.local/run-20261229-071752/results.csv) and [case dashboard](../.local/run-20261229-071752/features.html) are private artifacts.

The checkout uses `gem-v4.7.7.1-integration` based on `origin/loopsider-4.7.7` at e507b0b7ac. The runtime gem remains 4.7.7.1 at 48ff24f862c56bb108adb054a8325cb4da0577f9 on `mastodon-4.7.7`.

## Regressions

- **QA-01** reproduced all 36 failures. The private test clone now reuses the fork's channel tables and supplies the required slug. A test that previously inserted two memberships for the same account and channel now creates two distinct channels. The no-dashboard example verifies the missing-table path inside a rolled-back test transaction. All 36 passed on both the fork and the separate no-dashboard control. The [test patch](../patches/channel-fixtures.patch) applies to a fresh clone. The remote gem repository has not changed.
- **QA-02** reproduced the hidden Open action. Removing aria-hidden on the interactive button restored its accessible role and name. All six focused stories passed with the original click assertion.
- **QA-03** reproduced a missing port in the Host header. The request builder now includes the normalized non-default port, without user information. All 31 request examples passed, including the new default and non-default port cases.

## Results

| Suite                                             | Observed                                                     |
| ------------------------------------------------- | ------------------------------------------------------------ |
| Mastodon RSpec                                    | 7,702 examples, 0 failures, 4 pending, seed 55179            |
| Search and system                                 | 17 and 26 passed                                             |
| Migrations                                        | Prepare, populated upgrade and split upgrade passed          |
| Gem standalone                                    | 1,984 examples, 0 failures, 446 pending                      |
| Gem PostgreSQL                                    | 39 examples, 0 failures, 2 pending                           |
| Gem inside Mastodon                               | 977 examples, 0 failures, 2 pending                          |
| Gem browser and JavaScript                        | 26 browser, 3 Node and 4 Vitest checks passed                |
| Mastodon JavaScript                               | 4,052 passed                                                 |
| Storybook                                         | 219 passed across 43 files with no unhandled WebSocket error |
| Types, application JS/CSS lint, focused Ruby lint | Passed                                                       |

Vitest now uses its own WebSocket port. Storybook passed in the same run as both JavaScript suites and type checking.

## Browser and federation checks

[Playwright](../.local/test-e2e-20261229-073425/html/index.html) passed 49 applicable tests across Chromium, Firefox and WebKit at desktop and mobile widths. The desktop Chromium recording case was excluded on five other projects. The social API checks, search and both owner sign-ins passed.

The [federation run](../.local/run-20261229-071752/federation.log) passed actor URL discovery, follow, delivery, favourite, reply, edit, local-only isolation and deletion. A signed request fetched the featured collection and its first page on port 3100. The pagination check also invoked the real collection sync service. Five collection jobs from before the fix were recovered during the earlier verification. This run required no manual job retries.

## Scope

The core run matched 492 of 547 registered cases. The [extended local run](extended-4.7.7.1.md) supplied passing evidence for the other 55 and investigated pending examples. Pending and unmatched cases are excluded from passes. Discovery by bare account address with a port remains outside this pagination fix. No clean-machine, production or staging validation was performed.
