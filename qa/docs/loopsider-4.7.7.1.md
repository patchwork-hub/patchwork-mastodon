# Loopsider integration QA · 28 December 2026

**Historical report.** See the [follow-up regression results](regression-4.7.7.1.md) for the current status.

**Original recommendation — hold release approval.** The local instance and peer work for the tested journeys. The consuming fork still has 36 failing gem examples, one Storybook accessibility failure, and a reproducible federation pagination issue on nonstandard ports. No production or staging sign-off was performed.

## Build and environment

- Patchwork Mastodon 4.7.7 at `e507b0b7ac` on `gem-v4.7.7.1-integration`, compared with `origin/loopsider-4.7.7`. The integration changes are local.
- Patchwork newsmast_mastodon 4.7.7.1 from `mastodon-4.7.7`, pinned to `48ff24f862c56bb108adb054a8325cb4da0577f9`. The installer updates two composer files and two Chewy search index definitions. Apply the installer before compiling the frontend.
- Native macOS development servers with separate PostgreSQL databases, Redis services, local media and search prefixes. The two servers share a local self-signed certificate. Browser tests run on a third fixture site.
- Ruby 4.0.10, Bundler 4.0.18, Node 24.19.0, Yarn 4.18.1. Ruby dependencies and the production-mode frontend build passed locally. No application bug fixes, pushes or deployments.

## Evidence

Use the [runbook](../README.md) to repeat these checks. The local artifact paths below are relative to `qa/.local` and excluded from version control. Suites ran individually. The combined `qa/scripts/qa all` command and a clean-machine setup have not been validated end to end. Counts overlap across runs and must not be added together. Pending examples do not count as passes.

| Suite                                                      | Observed result                                                                                 | Evidence                              |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ------------------------------------- |
| Mastodon default RSpec                                     | 7,700 examples, 0 failures, 4 pending (two media metadata and two signature checks), seed 52892 | server.log, server.json               |
| Mastodon JavaScript and streaming system examples          | 26 passed                                                                                       | system-local.log                      |
| Tagged search specs                                        | 17 passed                                                                                       | search.log                            |
| Database migrations                                        | Prepare, populated upgrade and two-step upgrade passed                                          | migrations.log                        |
| Host regression comparison                                 | 294 passed on integration and 294 on the base with the original tagged gem                      | current-https.log, baseline-https.log |
| Mastodon JavaScript                                        | 4,052 passed in 27 files                                                                        | js.log                                |
| TypeScript, application JS/CSS lint, focused index RuboCop | Passed                                                                                          | types.log, lint.log, ruby-lint.log    |
| Storybook                                                  | 218 passed, 1 failed, 1 unhandled Vite WebSocket error                                          | story2.log, alert.log                 |
| Gem standalone                                             | 1,984 examples, 0 failures, 446 pending                                                         | standalone.log                        |
| Gem PostgreSQL subset                                      | 39 examples, 0 failures, 2 pending                                                              | gem-pg.log                            |
| Gem inside this fork                                       | 977 examples, 36 failures, 2 pending                                                            | gem-host.json                         |
| Gem in the comparison schema                               | 977 examples, 0 failures, 2 pending                                                             | gem-schema-control.json               |
| Gem browser                                                | 26 passed                                                                                       | gem-evidence.log                      |
| Gem JavaScript                                             | 3 Node checks and 4 Vitest checks passed                                                        | gem-node.tap, gem-vitest.json         |
| Six Playwright projects                                    | 47 passed in the expanded sweep, 2 passed on focused rerun, 5 desktop-only exclusions           | final-browser, firefox-recheck        |
| Local federation and local API                             | Passed for the journeys below                                                                   | final-fed.log, api-final.log          |
| Owner access                                               | Dashboard, accounts and email inbox opened on both sites                                        | owners.log                            |

## What worked

- Owners could authenticate on each instance. Standard accounts could access home and were denied the owner dashboard. The administrator could open branding and the audit log. The moderator could open reports and accounts.
- The channel fixture signed in and opened preferences. The recorded Chromium composer journey posted a local-only status, checked the returned flag and verified the post on home. The media check uploaded an image with a description and created and cancelled a scheduled post.
- API checks covered private follow approval, lists, poll voting, direct visibility for a recipient and denial to an unmentioned user, mute and block reversals, favourites, bookmarks, boosts, replies, editing, reaction changes and alt-text persistence.
- Account, hashtag and status searches returned the seeded local data. The edited test post appeared through the search API after scheduled indexing. A short polling window was insufficient. The harness allows up to 60 polls with two seconds between attempts.
- The peer discovered Alice via the actor URL, followed her, received a federated status, favourited it and replied. The author edit and deletion propagated. A local-only post was absent from the peer timeline during the positive delivery check. Bare address lookup with a port did not resolve in the initial search.
- All three browsers ran at desktop and mobile viewport widths. The actual Playwright recording reference is desktop Chromium. Two Firefox mobile logins initially returned HTTP 429. Both passed on rerun. The test helper now waits for one short server-provided reset interval. The limit itself was preserved.

## Defect register

### QA-01 · High · Host-mode channel fixtures conflict with the fork schema

Run `qa/scripts/qa gem-host`. The channel login, boost and default visibility specs expect the dashboard tables to be absent. The actual schema already contains them. Thirty-five cases fail during table creation and one explicitly asserts a table is absent. These are test compatibility failures. They prevent release confidence in those cases and do not by themselves demonstrate 36 broken features.

Run `qa/scripts/qa gem-schema-control` for the comparison. Only in a new synthetic database clone, five tables are renamed so the gem can build its fixtures. The same 977 examples then have no failures. The real fork result remains the release result. Adapt the channel fixtures to support both schema layouts and rerun against the unmodified fork. Leave the deployed tables intact.

### QA-02 · Medium · Alert action is hidden from accessibility queries

Run `qa/scripts/qa story app/javascript/mastodon/components/alert/alert.stories.tsx`. The With Action story expects a button named Open. The rendered button has aria-hidden set to true. The focused test reproduced the failure. The alert component and story were unchanged from the base. Review accessibility semantics before changing the test. The full Storybook run also logged a Vite socket error that was absent from the focused run.

### QA-03 · Medium · Featured-collection pagination loses the local port

The retry queues showed five ActivityPub featured-collection jobs trying to connect without the port. On the same local endpoint, the first-page URL retains the port when Host includes it and loses it when Host omits it. The request builder sets Host from the hostname. Treat this as a local nonstandard-port compatibility issue until verified on ordinary HTTPS endpoints. Verify the Host header and request signatures together before changing application behaviour.

## Coverage and limits

The dashboard and case register for this initial run matched named gem cases by file and description. The register contains 547 cases across 16 features. Of these, 456 matched passes, 36 matched failures and 55 lacked equivalent evidence. The missing evidence covers 24 production-mode API cases, 16 staging cases, 11 federation rehearsal cases, and 4 search-backend checks. Development checks do not substitute for those specific environments.

Local health checks after restarting both servers returned 200 for the web, streaming, instance metadata and search cluster endpoints. In a warm sample, the two instance metadata responses took 105 and 104 ms. These figures include local development overhead. No production capacity, real-device accessibility, destructive recovery, remote provider, full OpenSearch matrix or live federation certification is implied.

The first full server runs exposed environment interactions with Redis URLs, replica reads, restrictive file mode creation and HTTP-only test settings. The harness now separates the HTTPS request-spec domain from the HTTP Capybara server. The initial fork browser configuration also requested a missing avatar through an external tunnel. The corrected browser configuration stays on localhost. No real customer data was used.
