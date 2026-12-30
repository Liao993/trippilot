"""A neighbourhood is (group, name): Lisbon has two "Ventosa".

The st_* functions exist only on Databricks. Simple stand-ins for rectangles let
the pairing and join logic run in `just check`.
"""

import json
import re
import sys
from pathlib import Path

import pytest

from src import pipeline
from src.airbnb.neighbourhoods_silver import (
    build_location_check,
    classify_neighbourhoods,
    merge_split_shapes,
)
from tests.airbnb.test_neighbourhoods_silver import (
    EAST_SQUARE,
    UNIT_SQUARE,
    _base_geometry_row,
    _base_list_row,
    _geometry_slice,
    _list_slice,
    _spark,
)

ROOT = Path(__file__).resolve().parents[2]


def _box(geojson):
    points = json.loads(geojson)["coordinates"][0]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return f"{min(xs)},{min(ys)},{max(xs)},{max(ys)}"


def _contains(box, point):
    if box is None:
        return None
    x0, y0, x1, y1 = map(float, box.split(","))
    x, y = map(float, point.split(","))
    return x0 < x < x1 and y0 < y < y1


@pytest.fixture
def spark():
    session = _spark()
    from pyspark import cloudpickle

    # Spark workers cannot import a test module, so ship the stand-ins by value.
    cloudpickle.register_pickle_by_value(sys.modules[__name__])
    session.udf.register("st_geogfromgeojson", lambda text: text)
    session.udf.register("st_area", lambda _: 1e6, "double")
    session.udf.register("st_geomfromgeojson", _box)
    session.udf.register("st_point", lambda x, y, srid: f"{x},{y}")
    session.udf.register("st_contains", _contains, "boolean")
    return session


def _pairs(spark, *rows):
    """Classify (group, name, shape) rows published on both sides."""
    return classify_neighbourhoods(
        _list_slice(
            spark,
            [
                _base_list_row(neighbourhood_group=g, neighbourhood=n)
                for g, n, _ in rows
            ],
        ),
        _geometry_slice(
            spark,
            [
                _base_geometry_row(
                    neighbourhood_group=g, neighbourhood=n, geometry_json=s
                )
                for g, n, s in rows
            ],
        ),
    )


VENTOSA = (
    ("Alenquer", "Ventosa", UNIT_SQUARE),
    ("Torres Vedras", "Ventosa", EAST_SQUARE),
)


def test_a_shared_name_is_two_neighbourhoods_and_other_keys_stay(spark):
    accepted, rejected = _pairs(spark, *VENTOSA, ("Alenquer", "Ota", UNIT_SQUARE))

    assert rejected.count() == 0
    assert {
        (r["neighbourhood_group"], r["neighbourhood_key"]) for r in accepted.collect()
    } == {
        ("Alenquer", "toronto|alenquer|ventosa"),
        ("Torres Vedras", "toronto|torres vedras|ventosa"),
        ("Alenquer", "toronto|ota"),
    }


def test_the_same_name_twice_in_one_group_is_still_rejected(spark):
    row = ("Alenquer", "Ventosa", UNIT_SQUARE)
    accepted, rejected = classify_neighbourhoods(
        _list_slice(
            spark,
            [_base_list_row(neighbourhood_group=row[0], neighbourhood=row[1])] * 2,
        ),
        _geometry_slice(
            spark,
            [_base_geometry_row(neighbourhood_group=row[0], neighbourhood=row[1])],
        ),
    )

    assert accepted.count() == 0
    assert all("DUPLICATE_NAME" in r["reject_reasons"] for r in rejected.collect())


def test_a_blank_row_is_rejected_and_the_rest_accepted(spark):
    accepted, rejected = _pairs(
        spark, ("", "Mitte", UNIT_SQUARE), ("", "", EAST_SQUARE)
    )

    assert [r["neighbourhood_group"] for r in accepted.collect()] == [None]
    assert [r["reject_reasons"] for r in rejected.collect()] == [["MISSING_NAME"]] * 2


def test_shapes_of_one_name_in_two_groups_are_not_merged(spark):
    frame = _geometry_slice(
        spark,
        [
            _base_geometry_row(neighbourhood_group=g, neighbourhood=n, geometry_json=s)
            for g, n, s in VENTOSA
        ],
    )

    assert merge_split_shapes(frame).count() == 2


def test_location_check_uses_the_group_of_a_shared_name(spark):
    accepted, _ = _pairs(spark, *VENTOSA, ("Alenquer", "Ota", UNIT_SQUARE))
    listing = {
        "city_id": "toronto",
        "snapshot_date": "2026-09-16",
        "latitude": 0.5,
        "longitude": 2.5,
        "source_file_id": "f",
        "source_run_id": "r",
    }
    listings = spark.createDataFrame(
        [
            {
                **listing,
                "listing_id": i,
                "neighbourhood_group_cleansed": g,
                "neighbourhood_cleansed": n,
            }
            for i, g, n in (
                ("east", "Torres Vedras", "Ventosa"),
                ("west", "Alenquer", "Ventosa"),
                ("unique", None, "Ota"),
            )
        ]
    )

    result = build_location_check(listings, accepted).collect()

    assert len(result) == 3
    assert {r["listing_id"]: r["status"] for r in result} == {
        "east": "INSIDE",
        "west": "OUTSIDE_STATED",
        "unique": "OUTSIDE_STATED",
    }


def test_fully_blank_rows_are_not_listed_neighbourhoods(spark, monkeypatch):
    monkeypatch.setattr(pipeline, "resolve_table", lambda key, catalog: "counted")
    city = {"city_id": "berlin", "snapshot_date": "2026-09-19"}
    spark.createDataFrame(
        [
            {
                **city,
                "_city": "berlin",
                "_snapshot_date": "2026-09-19",
                "neighbourhood_group": g,
                "neighbourhood": n,
                "geometry_json": "{}",
                "neighbourhood_cleansed": None,
            }
            for g, n in (("Mitte", "Wedding"), (None, None), (" ", ""), ("Mitte", None))
        ],
        "city_id string, snapshot_date string, _city string, _snapshot_date string, "
        "neighbourhood_group string, neighbourhood string, geometry_json string, "
        "neighbourhood_cleansed string",
    ).createOrReplaceTempView("counted")

    counts = pipeline.silver_counts(spark, "any", "berlin", "2026-09-19")

    # A group without a name is a broken row, so it still counts.
    assert counts["listed_neighbourhoods"] == 2


def test_gold_listing_keys_follow_the_reference(spark):
    city = ("lisbon", "2026-09-19")
    columns = [
        "snapshot_date",
        "listing_id",
        "neighbourhood_cleansed",
        "neighbourhood_group_cleansed",
        "room_type",
        "property_type",
        "accommodates",
        "bedrooms",
        "beds",
        "latitude",
        "longitude",
        "minimum_nights",
        "availability_30",
        "availability_365",
        "price",
        "currency",
        "review_scores_rating",
        "review_scores_cleanliness",
        "review_scores_location",
        "number_of_reviews",
        "number_of_reviews_ltm",
        "host_is_superhost",
        "calculated_host_listings_count",
        "validation_warning_reasons",
        "price_quote_raw",
        "price_quote_checkin_date",
        "price_quote_checkout_date",
        "amenities",
        "has_kitchen",
        "has_hair_dryer",
        "pets_allowed",
        "has_wifi",
        "has_laundry",
        "has_outdoor_space",
    ]
    rows = [
        {
            "snapshot_date": city[1],
            "listing_id": i,
            "neighbourhood_cleansed": n,
            "neighbourhood_group_cleansed": g,
        }
        for i, g, n in (
            ("1", "Alenquer", "Ventosa"),
            ("2", "Torres Vedras", "Ventosa"),
            ("3", None, "Ota"),
        )
    ]
    schema = ", ".join(f"{name} string" for name in ["city_id", *columns])
    spark.createDataFrame(
        [
            tuple({"city_id": city[0], **row}.get(c) for c in ["city_id", *columns])
            for row in rows
        ],
        schema,
    ).createOrReplaceTempView("listings")
    spark.createDataFrame(
        [
            (*city, "Ventosa", "Alenquer", "lisbon|alenquer|ventosa"),
            (*city, "Ventosa", "Torres Vedras", "lisbon|torres vedras|ventosa"),
            (*city, "Ota", "Alenquer", "lisbon|ota"),
        ],
        "city_id string, snapshot_date string, neighbourhood string, "
        "neighbourhood_group string, neighbourhood_key string",
    ).createOrReplaceTempView("reference")

    sql = (ROOT / "dbt/models/staging/stg_silver__listings.sql").read_text()
    sql = re.sub(r"\{\{\s*source\([^}]*\}\}", "listings", sql)
    sql = re.sub(r"\{\{\s*ref\([^}]*\}\}", "reference", sql)
    sql = sql.replace("{{ only_ready_cities() }}", "")
    result = spark.sql(sql).collect()

    assert sorted((r["listing_id"], r["neighbourhood_key"]) for r in result) == [
        ("1", "lisbon|alenquer|ventosa"),
        ("2", "lisbon|torres vedras|ventosa"),
        ("3", "lisbon|ota"),
    ]
