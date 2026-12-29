# Extended local verification · 29 December 2026

All 55 previously unmapped case IDs matched passing local evidence. The [combined dashboard](../.local/combined-20261229-080141/features.html) includes 492 cases from the [core regression](regression-4.7.7.1.md) plus these [55 cases](../.local/combined-20261229-080141/extended.tsv). They span separate runs of the same integration checkout. The original 20-step command remains unchanged in scope.

| Case group        | Cases | Local evidence                                                                                                                                                                                     |
| ----------------- | ----: | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Live API          |    24 | [19 checks](../.local/live-20261229-075940/api.md) on synthetic accounts. Several registry entries share a check.                                                                                  |
| Staging rehearsal |    16 | [16 smoke checks](../.local/live-20261229-075940/smoke.md) in Rails production mode on loopback, using OpenSearch 2.19.9 and test-only mail. Also passed with Elasticsearch 7.17.4.                |
| Federation        |    11 | [Two-server rehearsal](../.local/federation-20261229-075053/federation.md) with isolated databases, nginx observation and local test domains. Port 19443 carried HTTPS between the test processes. |
| Search            |     4 | Seed, deploy, update, queue and rebuild assertions passed with OpenSearch 2.19.9, Elasticsearch 8.19.2 and Elasticsearch 7.17.4.                                                                   |

## Pending examples

The three gem RSpec configurations reported 450 pending entries. Matching by spec path, line and full description identified 448 distinct examples. [Targeted reruns](../.local/gem-pending-20261229-075343/matched.tsv) passed 446 inside Mastodon and two standalone. The configured skips remain in the original suites.

The four skipped Mastodon examples ran separately from private copies with just the skip annotations removed. Both signature verification examples passed. The HEIC and AVIF metadata examples failed during image processing. The [image policy](../../config/initializers/vips.rb) restricts allowed loaders, and HEIF is deliberately disabled in the [specs](../../spec/models/media_attachment_spec.rb). Keep that restriction in place pending a separate media-support decision. These failures are outside the gem case registry.

See the [rerun guide](../README.md#extended-local-verification) and [staging plan](staging-plan.md). No remote environment was tested and no release approval is implied.
