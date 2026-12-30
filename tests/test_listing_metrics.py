"""The metric view's formulas, run on invented listings in local Spark (F15.2)."""

import csv

import pytest
import yaml

from src.common.environment import repo_root
from tests.airbnb.test_neighbourhoods_silver import _spark

METRICS = [
    "listing_count",
    "short_stay_price_share",
    "median_price_cad",
    "median_price_local",
    "low_price_cad",
    "high_price_cad",
    "entire_home_share",
    "avg_review_score",
    "median_stop_distance_m",
    "near_stop_share",
    "median_airport_distance_m",
    "monthly_median_price_cad",
]

COLUMNS = (
    "price double, price_cad double, price_quote_nights int, "
    "has_short_stay_price boolean, currency string, is_entire_home boolean, "
    "review_scores_rating double, latitude double, longitude double, "
    "stops_status string, nearest_stop_distance_m int, airport_distance_m int"
)


@pytest.fixture
def spark():
    return _spark()


def definition() -> dict:
    """The YAML of the model, without the dbt config line and refs."""
    sql = (repo_root() / "dbt/models/gold/listing_metrics.sql").read_text()
    body = "\n".join(line for line in sql.splitlines() if not line.startswith("{{"))
    body = body.replace("{{ ref(", "").replace(") }}", "")
    return yaml.safe_load(body)


def listing(price=None, cad=None, nights=None, currency="CAD", **other):
    row = {
        "price": price,
        "price_cad": cad,
        "price_quote_nights": nights,
        "has_short_stay_price": price is not None
        and nights is not None
        and nights < 28,
        "currency": currency,
        "is_entire_home": False,
        "review_scores_rating": None,
        "latitude": 1.0,
        "longitude": 1.0,
        "stops_status": "found",
        "nearest_stop_distance_m": None,
        "airport_distance_m": None,
        **other,
    }
    return tuple(row[name.split()[0]] for name in COLUMNS.split(", "))


def measure(spark, rows, name):
    expr = {m["name"]: m["expr"] for m in definition()["measures"]}[name]
    spark.createDataFrame(rows, COLUMNS).createOrReplaceTempView("listings")
    return spark.sql(f"select {expr} as value from listings").first()["value"]


def test_the_view_has_exactly_the_agreed_metrics_and_each_is_described():
    view = definition()
    assert [m["name"] for m in view["measures"]] == METRICS
    for field in view["measures"] + view["dimensions"]:
        assert field["comment"], field["name"]
        assert len(field.get("synonyms", [])) <= 10, field["name"]
    assert all(f.get("synonyms") for f in view["measures"] + view["dimensions"])


def test_every_cad_number_says_it_is_approximate_and_of_which_date():
    with open(repo_root() / "dbt/seeds/exchange_rates.csv") as file:
        dates = {row["record_date"] for row in csv.DictReader(file)}
    assert dates == {"2026-09-30"}, "a new rate date: update the descriptions"
    view = definition()
    for field in view["measures"] + view["dimensions"]:
        if field["name"].endswith("_cad"):
            text = " ".join(field["comment"].split())
            assert "pproximate" in text and "30 September 2026" in text, field["name"]


def test_short_and_long_stay_prices_stay_apart(spark):
    rows = [
        listing(100.0, 100.0, 2),
        listing(300.0, 300.0, 27),
        listing(40.0, 40.0, 28),
        listing(60.0, 60.0, 30),
        listing(999.0, 999.0, None),
        listing(),
    ]
    assert measure(spark, rows, "median_price_cad") == 200
    assert measure(spark, rows, "monthly_median_price_cad") == 50
    assert measure(spark, rows, "low_price_cad") == 150
    assert measure(spark, rows, "high_price_cad") == 250
    assert float(measure(spark, rows, "short_stay_price_share")) == pytest.approx(
        2 / 6, abs=1e-4
    )


def test_local_price_is_empty_when_currencies_are_mixed(spark):
    one = [listing(100.0, 100.0, 2), listing(300.0, 300.0, 2)]
    assert measure(spark, one, "median_price_local") == 200
    mixed = one + [listing(100.0, 189.0, 2, currency="GBP")]
    assert measure(spark, mixed, "median_price_local") is None


def test_near_stop_share_counts_listings_with_a_position(spark):
    rows = [
        listing(nearest_stop_distance_m=500),
        listing(nearest_stop_distance_m=501),
        listing(latitude=None),
    ]
    assert float(measure(spark, rows, "near_stop_share")) == 0.5
    # A city without rail was looked at and has none: 0. No stops file: empty.
    none_found = [listing(stops_status="none found")]
    assert float(measure(spark, none_found, "near_stop_share")) == 0
    assert measure(spark, [listing(stops_status=None)], "near_stop_share") is None


def test_stay_length_names_each_listing(spark):
    expr = {d["name"]: d["expr"] for d in definition()["dimensions"]}["stay_length"]
    rows = [
        listing(1.0, 1.0, 27),
        listing(1.0, 1.0, 28),
        listing(1.0, 1.0, None),
        listing(),
    ]
    spark.createDataFrame(rows, COLUMNS).createOrReplaceTempView("listings")
    values = [r[0] for r in spark.sql(f"select {expr} from listings").collect()]
    assert values == ["short", "monthly", "unknown length", "no price"]


def test_the_currency_check_reads_the_symbol_when_there_is_no_code(spark):
    sql = (repo_root() / "dbt/models/staging/stg_silver__listings.sql").read_text()
    start = sql.index("    -- The currency the file names")
    expr = sql[start : sql.index("as currency_in_file", start)]
    spark.createDataFrame(
        [
            ('{"currency": "CAD", "price_string": "$1.00"}',),
            ('{"currency": null, "price_string": "฿35,138.00"}',),
            ('{"currency": null, "price_string": "Ft 54,800.00"}',),
            ('{"currency": null, "price_string": "KSh 59,436.00"}',),
            ('{"currency": null, "price_string": "Kč 5,740.25"}',),
            ('{"currency": null, "price_string": "$10.00"}',),
        ],
        "price_quote_raw string",
    ).createOrReplaceTempView("quotes")
    found = [r[0] for r in spark.sql(f"select {expr} from quotes").collect()]
    assert found == ["CAD", "THB", "HUF", "KES", "CZK", None]
