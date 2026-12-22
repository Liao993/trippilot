# ADR-011: Build Gold from one fact, one dimension and two summaries

Status: Accepted, 2026-12-03 (recorded 2026-12-22)
Feature: F10 Gold products (PRs [#47](https://github.com/Liao993/trippilot/pull/47), [#48](https://github.com/Liao993/trippilot/pull/48), [#49](https://github.com/Liao993/trippilot/pull/49))

## Context
Gold is what the app and the AI will read, so each table needs a clear meaning, safe fields and honest numbers.

## Decision
| Table | One row per |
| --- | --- |
| `fct_listing_snapshot` | Listing, city and snapshot |
| `dim_neighbourhood` | Official neighbourhood in a city |
| `agg_neighbourhood_profile` | Neighbourhood, city and snapshot |
| `agg_city_profile` | City and snapshot |

- Neighbourhoods come from the city's official list in Silver.
- No personal host details reach Gold.
- Missing prices are left out of price figures and never filled in. Each price keeps its currency.

## Alternatives
- **Build neighbourhoods from the names found in listings.** This was approved first, then changed in F10.3 once the official list was in Silver. With listing names, an area with no listings would disappear. A test still checks that every listing's neighbourhood is on the official list.
- **Read the neighbourhood file from Bronze.** Rejected because Gold reads only Silver.
- **Include the source's occupancy and revenue figures.** Rejected because they are estimates, not observations.

## Consequences
- A neighbourhood with no listings shows as zero instead of missing.
- The share of missing prices is reported, so a median is never read without its limits.
- `dim_neighbourhood` keeps only the latest snapshot, so it does not show how boundaries changed over time.
- The v35 plan still describes the first version of the neighbourhood decision. The code and this record are correct.
