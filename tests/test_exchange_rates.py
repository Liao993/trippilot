"""The rates file covers every currency of the city list (F15.1)."""

import csv

from src.common.city_registry import city_rows, load_city_registry
from src.common.environment import repo_root


def test_every_city_currency_has_one_rate_of_the_chosen_date():
    with open(repo_root() / "dbt" / "seeds" / "exchange_rates.csv") as file:
        rates = list(csv.DictReader(file))
    currencies = [rate["currency"] for rate in rates]
    registry = load_city_registry(repo_root())

    assert len(currencies) == len(set(currencies))
    assert {row["currency"] for row in city_rows(registry)} == set(currencies)
    assert {rate["record_date"] for rate in rates} == {"2026-09-30"}


def test_a_switched_off_city_keeps_its_name():
    registry = load_city_registry(repo_root())
    registry["cities"][0]["enabled"] = False

    assert registry["cities"][0]["city_id"] in {
        row["city_id"] for row in city_rows(registry)
    }


def test_city_rows_give_the_names_gold_shows():
    rows = {r["city_id"]: r for r in city_rows(load_city_registry(repo_root()))}

    assert rows["clark-county-nv"] == {
        "city_id": "clark-county-nv",
        "city_name": "Las Vegas",
        "country_code": "US",
        "country_name": "United States",
        "region": "Nevada",
        "currency": "USD",
    }
