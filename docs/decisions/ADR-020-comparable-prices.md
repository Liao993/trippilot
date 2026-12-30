# ADR-020: Compare prices in CAD, for short stays only

Status: Accepted, 2026-12-27
Feature: https://app.notion.com/p/4412e2445404805aa075e7a94f5f50ad

## Context
Prices are published in 19 currencies. Each price is a quote for one stay, and
many quotes are for 28 nights or more with a monthly discount. In the sandbox,
Toronto's median was 184 CAD with all quotes mixed, 290 for short stays and 94
for monthly stays.

## Decision
- `price_cad` sits beside `price`, converted at one fixed rate per currency: the
  US Treasury reporting rate of 2026-09-30, in a seed file in the repo.
- A price per night means a quote for a stay under 28 nights
  (`has_short_stay_price`). A price without quote dates does not count. The city
  and neighbourhood tables use only these.

## Alternatives
- Convert inside each query: it can be forgotten, and currencies get mixed.
- A monthly average from the Bank of Canada: it lacks five of the currencies.
- Keep all quotes mixed: cities with many monthly rentals look much cheaper.

## Consequences
CAD prices are approximate and for comparing, not paying. Fewer listings have a
usable price, and earlier medians change. New data of another quarter needs new
rate rows.
