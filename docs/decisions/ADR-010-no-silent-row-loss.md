# ADR-010: Accept or reject every Silver row with a reason

Status: Accepted, 2026-11-30 (recorded 2026-12-22)
Feature: F09 Listings Silver (PRs [#38](https://github.com/Liao993/trippilot/pull/38), [#41](https://github.com/Liao993/trippilot/pull/41), [#43](https://github.com/Liao993/trippilot/pull/43)), same pattern for neighbourhoods in F10.2 (PR [#47](https://github.com/Liao993/trippilot/pull/47))

## Context
Silently dropping bad rows makes later counts and prices wrong, and nobody can see why. In the Toronto data, 5,290 of 22,050 listings have no price.

## Decision
- Silver first converts types and keeps every row. A value that cannot be converted becomes null and is noted on the row.
- A second step applies 14 rules. Serious problems go to a rejected table with reason codes. Smaller ones, such as a missing price, stay accepted with a warning.
- Exact duplicates keep one row, chosen by a fixed order. If two rows share a key but disagree, all of them are rejected.
- Accepted plus rejected must equal the input, or nothing is written.

## Alternatives
- **Drop invalid rows.** Rejected because the loss would be invisible.
- **Reject listings with no price.** Rejected because it would remove 24% of Toronto, and the source allows a missing price.
- **Pick a winner when duplicates disagree.** Rejected because nothing in the source says which row is right.
- **Add rules such as a city boundary limit without evidence.** Rejected. Every limit comes from the contract or was measured on the data.

## Consequences
- Every row can be explained, and analysts can study what was rejected.
- Toronto had no rejected rows, so the reject rules are proven by tests and not yet by real bad data.
- There are more tables and more code to maintain than with a simple filter.
- The rules were measured on one city. Check them again when a second city is added.
