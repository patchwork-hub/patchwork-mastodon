# Loopsider local integration QA

Use this checkout of Patchwork Mastodon on an Apple Silicon Mac. The harness uses the gem revision in Gemfile.lock. It does not fetch the tip of the gem branch when running tests.

See [the regression report](docs/regression-4.7.7.1.md) for the fixes and local results.

## First run

Install the Ruby and Bundler versions from .ruby-version and Gemfile.lock and the Node version in .nvmrc. This machine uses rbenv, nvm, Corepack, Homebrew PostgreSQL 18, Redis, Elasticsearch 7.17.4 with openjdk@21, OpenSSL, rsync, Python 3 and the Mastodon native build prerequisites. The Elasticsearch configuration template and JDK paths in `qa/scripts/run` assume Homebrew under /opt/homebrew. Set aside several GB for the private data, compiled assets, browsers and results.

Run these commands from the repository root.

```sh
qa/scripts/qa setup
qa/scripts/qa start
qa/scripts/qa health
qa/scripts/qa smoke
```

Setup installs locked dependencies and Playwright browsers. It copies tracked working files to separate private sites, excludes environment files, applies the gem installer, prepares databases, provisions accounts, builds indexes, and builds the server frontend. It checks for differences from the installer output before building. Review any differences before applying generated files to the host. A newly created source file must be tracked before setup will copy it.

After changing application code, branches or gem pins, run `qa/scripts/qa stop 0 1 4` and repeat setup to refresh the private site copies and compiled assets. For an unchanged setup use start and health. The QA scripts use local ports and the current checkout's qa/.local directory. Use one checkout at a time with these port assignments. Never point the scripts at shared data. The stop command checks process ownership and preserves the data. The scripts do not register launch agents.

| Resource                         | Address or port        |
| -------------------------------- | ---------------------- |
| Owner instance                   | https://127.0.0.1:3100 |
| Peer                             | https://127.0.0.1:3101 |
| Browser fixtures                 | https://127.0.0.1:3104 |
| WebSocket TLS endpoints          | 4100, 4101, 4104       |
| Internal streams                 | 4200, 4201, 4204       |
| PostgreSQL                       | 55477                  |
| Redis                            | 16477 through 16484    |
| Elasticsearch HTTP and transport | 19200 and 19300        |
| Rails system tests               | 3000 and 4020          |

The local certificate is self-signed. Its public certificate is qa/.local/tls.crt. These scripts do not install a system trust root. Use only the loopback addresses above. Both sites use the same host with different ports, so open them in separate browser profiles to avoid sharing cookies. Only local synthetic data should be used. There is no network sandbox around these services. Avoid real account addresses and remote URLs.

Sign in at /auth/sign_in with owner@example.test. On macOS, copy the owner password without displaying it using `pbcopy < qa/.local/auth0/owner`. Substitute auth1 for the peer. The primary also has admin, moderator, alice, bob, charlie, channel_test and restricted_user at example.test. The peer has owner and bob. The fixtures include a private account, a silenced account, a channel community, and local-only posting. The built-in development inbox is /letter_opener. No public mail delivery is needed.

## Repeat the checks

Use `qa/scripts/qa all` after setup for a serial cycle. It stops the QA web processes, runs suites, records each exit status, starts the main pair again and exercises federation. The command exits unsuccessfully if any step failed. Inspect `qa/.local/run-*/results.csv`, the feature dashboard and sibling logs. Every row should have exit code 0. The test-e2e and api logs identify their separate timestamped evidence directories. Use the narrower commands below for iteration. Each row is a suffix to `qa/scripts/qa`.

| Command                           | Purpose                                                                                                                                                                                         |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| host                              | Default server RSpec suite. Accepts paths, line numbers and --seed                                                                                                                              |
| baseline                          | Same RSpec command against origin/loopsider-4.7.7 in a disposable copy with its original gem. Use for backend comparisons. Frontend packs are shared                                            |
| search                            | Tagged Elasticsearch examples in an isolated index prefix                                                                                                                                       |
| system                            | Tagged JavaScript and streaming system specs                                                                                                                                                    |
| migrations                        | Prepare, populated upgrade and two-step upgrade on newly created local databases                                                                                                                |
| gem                               | Standalone engine RSpec with the dummy app and the Node character-limit tests                                                                                                                   |
| gem-pg                            | PostgreSQL subset using the engine CI bootstrap                                                                                                                                                 |
| gem-host                          | Engine application specs in strict host mode. Script specs run standalone and browser specs run separately                                                                                      |
| gem-schema-control                | Diagnostic only. Clones the host test DB, renames five channel tables in the clone, then runs the same specs. The fork's real schema takes precedence                                           |
| gem-browser                       | Gem's browser specs executed through Mastodon's Rails helper                                                                                                                                    |
| gem-js                            | Local-only composer Vitest cases from the exact gem checkout                                                                                                                                    |
| features                          | Generate the filterable qa/.local/features.html dashboard and qa/.local/cases.tsv from the latest gem results                                                                                   |
| js, story, types, lint, ruby-lint | Run each separately. Ruby lint covers the generated indexes, request builder and request tests                                                                                                  |
| owners                            | Verify owner sign-in, dashboard, accounts and local inbox on both running instances                                                                                                             |
| smoke                             | Public instance, invalid sign-in, owner dashboard, normal user and permission checks                                                                                                            |
| test-e2e                          | All six Playwright projects. Accepts --headed, --ui, --project chromium, or -g @moderation                                                                                                      |
| record                            | Record the successful Chromium channel and local-only composer paths as well as failures                                                                                                        |
| api                               | Social workflows, search, reactions and alt-text persistence on the fixture site                                                                                                                |
| federation                        | Discovery through the remote actor URL, follow, delivery, favourite, reply, edit, local-only isolation, deletion and signed featured-collection pagination on port 3100. Start both sites first |
| latest                            | Open the most recent Playwright HTML report locally                                                                                                                                             |
| stop                              | Stop all managed QA services. Use stop 4 to stop only the browser fixture site                                                                                                                  |

The browser and API commands require the local infrastructure. They start site 4 on demand. Use `qa/scripts/qa tokens` to renew expired local API credentials. Use `qa/scripts/qa seed` to provision missing fixture accounts. The ordinary fixtures on site 4 are disposable. The browser login rate limits still apply. A short HTTP 429 reset can add up to five minutes. Use smaller groups when repeating suites within the same hour.

The full suite uses separate test databases and cache ports. Request specs use the synthetic HTTPS host loopsider.example.org. Capybara serves HTTP on localhost without an external tunnel. Run one command per suite at a time. The Redis configuration unit specs require an unset port to verify defaults. A scoped helper removes that variable during those examples only, after Rails connects to its isolated services. Test files use ordinary file permissions inside a private directory so the suspension specs can verify permission changes.

## Channel fixtures and targeted regression

The harness applies [the channel fixture patch](patches/channel-fixtures.patch) to the private gem test clone only. The application uses the unmodified gem from the lockfile. The patch reuses existing tables, supplies required slugs and creates separate channels for deleted and active memberships. The no-dashboard example temporarily renames the admin table inside its rollback transaction. No assertion is skipped. On a new gem revision, review any patch mismatch before continuing.

Run these commands from the repository root with the local infrastructure running. The schema control uses a disposable database and is a separate diagnostic.

```sh
qa/scripts/qa gem-host spec/requests/channel_{login,boosts,default_visibility}_spec.rb
qa/scripts/qa gem-schema-control spec/requests/channel_{login,boosts,default_visibility}_spec.rb
qa/scripts/qa story app/javascript/mastodon/components/alert/alert.stories.tsx
qa/scripts/qa host spec/lib/request_spec.rb
qa/scripts/qa federation
```

## Evidence

The Playwright report folder contains HTML, JSON, JUnit XML, dashboard and home screenshots, and failure artifacts. Use `node_modules/.bin/playwright show-trace PATH_TO_TRACE.zip` to inspect an individual failure. Mobile projects use browser viewport sizes, not physical devices. The recorded composer reference runs in desktop Chromium only.

Keep qa/.local, browser authentication state, Rails test logs, tmp/capybara, screenshots, videos and traces private. They can contain session information. Review disk usage between runs. Logs and migration comparison databases accumulate. Never publish raw artifacts or use real credentials for testing.

The feature lookup compares exact test names and files. Unmapped means no matching JSON evidence. This is a diagnostic aid, not an upstream CI or release certification. Inspect archived results before rerunning focused subsets, which replace the latest suite JSON.

## Extended local verification

Use the same working tree, gem revision and compiled assets as the core run. After `qa/scripts/qa all`, keep PostgreSQL and Redis running and leave fixture site 4 stopped. Run these checks serially. The extra dependencies are Docker Desktop, nginx and OpenSSL with support for -addext. Docker Desktop may automatically start existing containers. Ensure ports 3147–3149, 16486–16488, 19201, 19301 and 19443 are free.

Use the exact folder printed by the core run for CORE. Each command prints a private timestamped output directory. Synthetic databases accumulate in the local PostgreSQL cluster. Keep the evidence private, especially the federation directory containing credentials and request logs.

```sh
CORE=qa/.local/run-20261229-071752
python3 qa/scripts/pending_gem.py "$CORE"
qa/scripts/qa extended federation
qa/scripts/qa extended elastic8
qa/scripts/qa extended opensearch
qa/scripts/qa extended live
```

The pending gem command matches file, line and full example description to select reruns. It uses the ordinary host and standalone runners and writes a separate matched.tsv. The federation command starts two additional synthetic servers using the gem's rehearsal scripts. It maps loopback HTTPS traffic to port 19443 inside the test processes, changing no system DNS or trust settings. Both servers and nginx shut down after the test.

The two search commands use disposable Docker containers with Elasticsearch 8.19.2 and OpenSearch 2, separate local databases and fresh Redis. They execute the gem's index seed, deploy, query, rebuild and recheck stages. The live command uses OpenSearch 2 with a local production-mode site and test-only email. Its privileged synthetic accounts and API actions are for loopback only. For optional native Elasticsearch 7 checks, use `extended search` and `extended rehearsal`. These do not replace the CI version matrix.

To combine reports, use the exact paths printed by the corresponding commands. The order is important. Only combine runs from the same candidate. The script writes a new dashboard and an extended.tsv register. The original core report remains unchanged.

```sh
python3 qa/scripts/extended_report.py "$CORE" "$LIVE" "$FEDERATION" "$OPENSEARCH" "$ELASTIC8"
```

Run `qa/scripts/qa extended pending` separately to investigate the four intentionally skipped server tests. This command removes the two skip annotations in private copies only. It returns nonzero when the HEIF examples fail. No application image policy or tracked spec is changed.

See the [staging plan](docs/staging-plan.md) before using a remote tenant.
