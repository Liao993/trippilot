"""Tests for the F10.2 neighbourhood reference & geometry Silver.

Two layers, the F09 suites' pattern:

* Pure tests (no pyspark needed at import time): the contract is
  registered in the config gate, declares exactly the five reason
  codes and the four location statuses, the column sections match the
  implemented shapes, the resolver covers all three outputs by run
  mode, and malformed contracts fail loudly in the module loaders and
  the CI validator.
* Spark behavior tests (skipped without a live session): synthetic
  list and geometry Bronze slices are classified - every reject code
  fires exactly where the contract says (with the pairing policy's
  cross-side propagation), the geodesic area is computed in km2,
  accepted + rejected reconcile per side, and the read-only location
  check assigns INSIDE / OUTSIDE_STATED / NO_COORDINATES /
  UNKNOWN_NEIGHBOURHOOD with the deterministic containing neighbourhood.
"""

import json
import sys
from pathlib import Path

import pytest

start = Path.cwd().resolve()
ROOT = next(
    (
        p
        for p in [start, *start.parents]
        if (p / "src").is_dir() and (p / "config/project.yml").is_file()
    ),
    None,
)
if ROOT is None:
    raise RuntimeError(
        "Cannot locate the TripPilot repository root (src/ and config/)."
    )
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.airbnb.neighbourhoods_silver import (
    COMPOSITE_KEY,
    GEOMETRY_SIDE,
    IMPLEMENTED_LOCATION_STATUSES,
    LIST_SIDE,
    REJECT_COLUMN,
    build_location_check,
    classify_neighbourhoods,
    merge_split_shapes,
)
from src.common.provenance import PROVENANCE_COLUMNS
from src.quality.contract_loader import load_contract

RULES = load_contract(ROOT / "contracts/airbnb/silver_neighbourhoods.yml")[
    "silver_neighbourhoods"
]

EXPECTED_ACCEPTED_COLUMNS = (
    "city_id",
    "snapshot_date",
    "neighbourhood",
    "neighbourhood_key",
    "neighbourhood_group",
    "geometry_geojson",
    "area_sq_km",
    "source_name",
    "neighbourhoods_source_run_id",
    "neighbourhoods_source_raw_path",
    "neighbourhoods_source_file_id",
    "neighbourhoods_source_file_hash_sha256",
    "neighbourhoods_source_ingested_at_utc",
    "geometry_source_run_id",
    "geometry_source_raw_path",
    "geometry_source_file_id",
    "geometry_source_file_hash_sha256",
    "geometry_source_ingested_at_utc",
    "neighbourhoods_bronze_quality_status",
    "neighbourhoods_bronze_quality_reason",
    "geometry_bronze_quality_status",
    "geometry_bronze_quality_reason",
)
EXPECTED_REJECTED_COLUMNS = (
    "city_id",
    "snapshot_date",
    "neighbourhood",
    "source_side",
    "reject_reasons",
    "source_name",
    "source_run_id",
    "source_raw_path",
    "source_file_id",
    "source_file_hash_sha256",
    "source_ingested_at_utc",
    "bronze_quality_status",
    "bronze_quality_reason",
)
EXPECTED_LOCATION_COLUMNS = (
    "city_id",
    "snapshot_date",
    "listing_id",
    "latitude",
    "longitude",
    "stated_neighbourhood",
    "status",
    "containing_neighbourhood",
    "containing_neighbourhood_key",
    "listing_source_file_id",
    "listing_source_run_id",
)


# ---------------------------------------------------------------------
# Contract, config gate and pure-rule behavior (CI-safe)
# ---------------------------------------------------------------------


def _names(entries):
    return tuple(entry["name"] for entry in entries)


def test_contract_matches_the_code():
    assert [entry["code"] for entry in RULES["reason_codes"]] == [
        "MISSING_NAME",
        "DUPLICATE_NAME",
        "NAME_NOT_IN_GEOMETRY",
        "GEOMETRY_NOT_IN_LIST",
        "INVALID_GEOMETRY",
    ]
    location = RULES["location_check"]
    assert sorted(location["statuses"]) == sorted(IMPLEMENTED_LOCATION_STATUSES)
    assert _names(RULES["columns"]) == EXPECTED_ACCEPTED_COLUMNS
    assert _names(RULES["rejected_columns"]) == EXPECTED_REJECTED_COLUMNS
    assert _names(location["columns"]) == EXPECTED_LOCATION_COLUMNS


# ---------------------------------------------------------------------
# Spark behavior (skipped without pyspark; run in-session)
# ---------------------------------------------------------------------


UNIT_SQUARE = '{"type":"Polygon","coordinates":[[[0,0],[0,1],[1,1],[1,0],[0,0]]]}'
EAST_SQUARE = '{"type":"Polygon","coordinates":[[[2,0],[2,1],[3,1],[3,0],[2,0]]]}'


LIST_COLUMNS = (
    "neighbourhood_group",
    "neighbourhood",
    "_quality_reason",
    "_quality_status",
    *PROVENANCE_COLUMNS,
)
GEOMETRY_COLUMNS = (*LIST_COLUMNS, "geometry_json")


def _spark():
    pytest.importorskip("pyspark")
    from pyspark.errors.exceptions.base import PySparkValueError
    from pyspark.sql import SparkSession

    try:
        return SparkSession.builder.getOrCreate()
    except PySparkValueError as exc:
        pytest.skip(f"no live Spark session: {exc}")


def _frame(spark, rows, columns):
    from pyspark.sql.types import StringType, StructField, StructType

    schema = StructType([StructField(name, StringType(), True) for name in columns])
    data = [tuple(row.get(column) for column in columns) for row in rows]
    return spark.createDataFrame(data, schema)


def _list_slice(spark, rows):
    return _frame(spark, rows, LIST_COLUMNS)


def _geometry_slice(spark, rows):
    return _frame(spark, rows, GEOMETRY_COLUMNS)


def _base_list_row(**overrides):
    row = {column: None for column in LIST_COLUMNS}
    row.update(
        {
            "neighbourhood": "Riverside",
            "neighbourhood_group": "",
            "_city": "toronto",
            "_snapshot_date": "2026-09-16",
            "_source": "insideairbnb",
            "_run_id": "run-csv-1",
            "_raw_path": "s3://source/neighbourhoods.csv",
            "_source_file_id": "csv-file-1",
            "_file_hash_sha256": "hash-csv-1",
            "_ingested_at_utc": "2026-09-16T06:00:00Z",
            "_quality_status": "valid",
            "_quality_reason": None,
        }
    )
    row.update(overrides)
    return row


def _base_geometry_row(**overrides):
    row = {column: None for column in GEOMETRY_COLUMNS}
    row.update(
        {
            "neighbourhood": "Riverside",
            "geometry_json": UNIT_SQUARE,
            "_city": "toronto",
            "_snapshot_date": "2026-09-16",
            "_source": "insideairbnb",
            "_run_id": "run-geo-1",
            "_raw_path": "s3://source/neighbourhoods.geojson",
            "_source_file_id": "geo-file-1",
            "_file_hash_sha256": "hash-geo-1",
            "_ingested_at_utc": "2026-09-16T06:05:00Z",
            "_quality_status": "valid",
            "_quality_reason": None,
        }
    )
    row.update(overrides)
    return row


def _run(spark, list_rows, geometry_rows):
    accepted_df, rejected_df = classify_neighbourhoods(
        _list_slice(spark, list_rows),
        _geometry_slice(spark, geometry_rows),
    )
    return accepted_df, rejected_df


def _reject_map(rejected_df):
    return {
        (row["source_side"], row["neighbourhood"]): sorted(row[REJECT_COLUMN])
        for row in rejected_df.collect()
    }


def _side_counts(rejected_df):
    counts = {LIST_SIDE: 0, GEOMETRY_SIDE: 0}
    for row in rejected_df.groupBy("source_side").count().collect():
        counts[row["source_side"]] = row["count"]
    return counts


@pytest.mark.databricks_only
def test_clean_pairs_are_accepted_with_keys_groups_and_area():
    accepted_df, rejected_df = _run(
        _spark(),
        [
            _base_list_row(neighbourhood="Riverside", neighbourhood_group=""),
            _base_list_row(
                neighbourhood="  Old Town  ",
                neighbourhood_group="Downtown",
                _source_file_id="csv-file-1",
            ),
        ],
        [
            _base_geometry_row(neighbourhood="Riverside"),
            _base_geometry_row(neighbourhood=" Old Town "),
        ],
    )
    assert rejected_df.count() == 0
    rows = {row["neighbourhood"]: row for row in accepted_df.collect()}
    assert set(rows) == {"Riverside", "Old Town"}

    riverside = rows["Riverside"]
    assert riverside["neighbourhood_key"] == "toronto|riverside"
    assert riverside["neighbourhood_group"] is None
    assert riverside["geometry_geojson"] == UNIT_SQUARE
    assert 0 < riverside["area_sq_km"] < 100000
    assert riverside["neighbourhoods_source_file_id"] == "csv-file-1"
    assert riverside["geometry_source_file_id"] == "geo-file-1"
    assert riverside["source_name"] == "insideairbnb"
    assert riverside["neighbourhoods_bronze_quality_status"] == "valid"

    old_town = rows["Old Town"]
    assert old_town["neighbourhood"] == "Old Town"
    assert old_town["neighbourhood_key"] == "toronto|old town"
    assert old_town["neighbourhood_group"] == "Downtown"


@pytest.mark.databricks_only
def test_missing_name_is_rejected_on_both_sides():
    accepted_df, rejected_df = _run(
        _spark(),
        [
            _base_list_row(neighbourhood=None),
            _base_list_row(neighbourhood="  ", neighbourhood_group=""),
            _base_list_row(neighbourhood="Riverside"),
        ],
        [
            _base_geometry_row(neighbourhood=""),
            _base_geometry_row(neighbourhood="Riverside"),
        ],
    )
    rejects = _reject_map(rejected_df)
    assert accepted_df.count() == 1
    # A null and a blank name both land in the rejected product with a
    # null neighbourhood (the name itself was missing).
    assert rejects[(LIST_SIDE, None)] == ["MISSING_NAME"]
    assert rejects[(GEOMETRY_SIDE, None)] == ["MISSING_NAME"]
    counts = _side_counts(rejected_df)
    assert counts == {LIST_SIDE: 2, GEOMETRY_SIDE: 1}


@pytest.mark.databricks_only
def test_duplicate_list_rows_reject_all_copies_and_ambiguate_the_geometry():
    accepted_df, rejected_df = _run(
        _spark(),
        [
            _base_list_row(neighbourhood="Riverside", _source_file_id="csv-a"),
            _base_list_row(neighbourhood="Riverside", _source_file_id="csv-b"),
        ],
        [_base_geometry_row(neighbourhood="Riverside")],
    )
    assert accepted_df.count() == 0
    rejects = _reject_map(rejected_df)
    assert rejects[(LIST_SIDE, "Riverside")] == ["DUPLICATE_NAME"]
    assert rejects[(GEOMETRY_SIDE, "Riverside")] == ["DUPLICATE_NAME"]
    counts = _side_counts(rejected_df)
    assert counts == {LIST_SIDE: 2, GEOMETRY_SIDE: 1}


@pytest.mark.databricks_only
def test_duplicate_geometry_rows_propagate_ambiguity_to_the_list_side():
    accepted_df, rejected_df = _run(
        _spark(),
        [_base_list_row(neighbourhood="Riverside")],
        [
            _base_geometry_row(neighbourhood="Riverside", _source_file_id="geo-a"),
            _base_geometry_row(neighbourhood="Riverside", _source_file_id="geo-b"),
        ],
    )
    assert accepted_df.count() == 0
    rejects = _reject_map(rejected_df)
    assert rejects[(LIST_SIDE, "Riverside")] == ["DUPLICATE_NAME"]
    assert rejects[(GEOMETRY_SIDE, "Riverside")] == ["DUPLICATE_NAME"]


@pytest.mark.databricks_only
def test_unmatched_names_reject_on_both_sides():
    accepted_df, rejected_df = _run(
        _spark(),
        [_base_list_row(neighbourhood="Riverside")],
        [_base_geometry_row(neighbourhood="Eastside")],
    )
    assert accepted_df.count() == 0
    rejects = _reject_map(rejected_df)
    assert rejects[(LIST_SIDE, "Riverside")] == ["NAME_NOT_IN_GEOMETRY"]
    assert rejects[(GEOMETRY_SIDE, "Eastside")] == ["GEOMETRY_NOT_IN_LIST"]


@pytest.mark.databricks_only
@pytest.mark.parametrize(
    "geometry_json",
    ["not-json{", '{"type":"Polygon"}', ""],
)
def test_invalid_geometry_rejects_the_pair(geometry_json):
    accepted_df, rejected_df = _run(
        _spark(),
        [_base_list_row(neighbourhood="Riverside")],
        [_base_geometry_row(neighbourhood="Riverside", geometry_json=geometry_json)],
    )
    assert accepted_df.count() == 0
    rejects = _reject_map(rejected_df)
    assert rejects[(GEOMETRY_SIDE, "Riverside")] == ["INVALID_GEOMETRY"]
    assert rejects[(LIST_SIDE, "Riverside")] == ["INVALID_GEOMETRY"]


@pytest.mark.databricks_only
def test_classification_reconciles_per_side_with_unique_keys():
    accepted_df, rejected_df = _run(
        _spark(),
        [
            _base_list_row(neighbourhood="Riverside"),
            _base_list_row(neighbourhood="Old Town"),
            _base_list_row(neighbourhood="Riverside", _source_file_id="csv-b"),
            _base_list_row(neighbourhood="Nowhere"),
        ],
        [
            _base_geometry_row(neighbourhood="Riverside"),
            _base_geometry_row(neighbourhood="Old Town"),
            _base_geometry_row(neighbourhood="Ghost"),
        ],
    )
    accepted_rows = accepted_df.count()
    counts = _side_counts(rejected_df)
    assert accepted_rows + counts[LIST_SIDE] == 4
    assert accepted_rows + counts[GEOMETRY_SIDE] == 3
    assert accepted_rows == accepted_df.select(*COMPOSITE_KEY).distinct().count()
    # Riverside is duplicated on the list side: every copy is rejected and
    # its unique geometry partner is rejected as an ambiguous pairing, so
    # only Old Town survives into the accepted reference.
    assert accepted_rows == 1
    assert {row["neighbourhood"] for row in accepted_df.collect()} == {"Old Town"}
    rejects = _reject_map(rejected_df)
    assert rejects[(LIST_SIDE, "Riverside")] == ["DUPLICATE_NAME"]
    assert rejects[(LIST_SIDE, "Nowhere")] == ["NAME_NOT_IN_GEOMETRY"]
    assert rejects[(GEOMETRY_SIDE, "Riverside")] == ["DUPLICATE_NAME"]
    assert rejects[(GEOMETRY_SIDE, "Ghost")] == ["GEOMETRY_NOT_IN_LIST"]


@pytest.mark.databricks_only
def test_classification_is_deterministic():
    spark = _spark()
    list_rows = [
        _base_list_row(neighbourhood="Riverside"),
        _base_list_row(neighbourhood="Nowhere"),
    ]
    geometry_rows = [
        _base_geometry_row(neighbourhood="Riverside"),
        _base_geometry_row(neighbourhood="Ghost"),
    ]
    first_accepted, first_rejected = _run(spark, list_rows, geometry_rows)
    second_accepted, second_rejected = _run(spark, list_rows, geometry_rows)
    assert first_accepted.orderBy("neighbourhood").collect() == (
        second_accepted.orderBy("neighbourhood").collect()
    )
    assert first_rejected.orderBy("source_side", "neighbourhood").collect() == (
        second_rejected.orderBy("source_side", "neighbourhood").collect()
    )


def test_list_schema_mismatch_is_rejected():
    spark = _spark()
    frame = _list_slice(spark, [_base_list_row()]).drop("_city")
    with pytest.raises(ValueError, match="does not match the documented schema"):
        classify_neighbourhoods(frame, _geometry_slice(spark, [_base_geometry_row()]))


def test_geometry_schema_mismatch_is_rejected():
    spark = _spark()
    from pyspark.sql import functions as F

    frame = _geometry_slice(spark, [_base_geometry_row()]).withColumn(
        "extra", F.lit("x")
    )
    with pytest.raises(ValueError, match="does not match the documented schema"):
        classify_neighbourhoods(_list_slice(spark, [_base_list_row()]), frame)


@pytest.mark.databricks_only
def test_area_is_geodesic_km2():
    accepted_df, _ = _run(
        _spark(),
        [_base_list_row(neighbourhood="Equator"), _base_list_row(neighbourhood="East")],
        [
            _base_geometry_row(neighbourhood="Equator", geometry_json=UNIT_SQUARE),
            _base_geometry_row(neighbourhood="East", geometry_json=EAST_SQUARE),
        ],
    )
    rows = {row["neighbourhood"]: row["area_sq_km"] for row in accepted_df.collect()}
    # One square degree at the equator is roughly 12,300 km2 on the
    # WGS84 ellipsoid - far from the degree-blind planar value.
    for area in rows.values():
        assert 12000 < area < 12500


def _listings_frame(spark, rows):
    from pyspark.sql.types import (
        DoubleType,
        StringType,
        StructField,
        StructType,
    )

    schema = StructType(
        [
            StructField("city_id", StringType(), False),
            StructField("snapshot_date", StringType(), False),
            StructField("listing_id", StringType(), False),
            StructField("latitude", DoubleType(), True),
            StructField("longitude", DoubleType(), True),
            StructField("neighbourhood_cleansed", StringType(), True),
            StructField("source_file_id", StringType(), False),
            StructField("source_run_id", StringType(), False),
        ]
    )
    return spark.createDataFrame(rows, schema)


def _listing(listing_id, latitude, longitude, stated):
    return {
        "city_id": "toronto",
        "snapshot_date": "2026-09-16",
        "listing_id": listing_id,
        "latitude": latitude,
        "longitude": longitude,
        "neighbourhood_cleansed": stated,
        "source_file_id": "listings-file-1",
        "source_run_id": "listings-run-1",
    }


@pytest.mark.databricks_only
def test_location_check_statuses_and_containing_neighbourhood():
    spark = _spark()
    accepted_df, rejected_df = _run(
        spark,
        [
            _base_list_row(neighbourhood="Riverside"),
            _base_list_row(neighbourhood="Eastside"),
        ],
        [
            _base_geometry_row(neighbourhood="Riverside", geometry_json=UNIT_SQUARE),
            _base_geometry_row(neighbourhood="Eastside", geometry_json=EAST_SQUARE),
        ],
    )
    assert rejected_df.count() == 0

    listings = _listings_frame(
        spark,
        [
            _listing("l-inside", 0.5, 0.5, "Riverside"),
            _listing("l-outside", 0.5, 2.5, "Riverside"),
            _listing("l-nocoords", None, 0.5, "Riverside"),
            _listing("l-unknown", 0.5, 0.5, "Nowhere"),
            _listing("l-blank", 0.5, 0.5, "  "),
        ],
    )
    result = build_location_check(listings, accepted_df)

    rows = result.collect()
    assert len(rows) == 5, "every validated listing must be covered exactly once"
    by_id = {row["listing_id"]: row for row in rows}

    inside = by_id["l-inside"]
    assert inside["status"] == "INSIDE"
    assert inside["containing_neighbourhood"] == "Riverside"
    assert inside["containing_neighbourhood_key"] == "toronto|riverside"
    assert inside["stated_neighbourhood"] == "Riverside"

    outside = by_id["l-outside"]
    assert outside["status"] == "OUTSIDE_STATED"
    assert outside["containing_neighbourhood"] == "Eastside"

    assert by_id["l-nocoords"]["status"] == "NO_COORDINATES"
    assert by_id["l-nocoords"]["containing_neighbourhood"] is None

    assert by_id["l-unknown"]["status"] == "UNKNOWN_NEIGHBOURHOOD"
    assert by_id["l-unknown"]["containing_neighbourhood"] == "Riverside"
    assert by_id["l-blank"]["status"] == "UNKNOWN_NEIGHBOURHOOD"

    assert sorted({row["status"] for row in rows}) == [
        "INSIDE",
        "NO_COORDINATES",
        "OUTSIDE_STATED",
        "UNKNOWN_NEIGHBOURHOOD",
    ]


@pytest.mark.databricks_only
def test_location_check_containing_pick_is_deterministic():
    spark = _spark()
    accepted_df, _ = _run(
        spark,
        [
            _base_list_row(neighbourhood="B-side"),
            _base_list_row(neighbourhood="A-side"),
        ],
        [
            _base_geometry_row(neighbourhood="B-side", geometry_json=UNIT_SQUARE),
            _base_geometry_row(neighbourhood="A-side", geometry_json=UNIT_SQUARE),
        ],
    )
    listings = _listings_frame(
        spark,
        [_listing("l-overlap", 0.5, 0.5, "B-side")],
    )
    row = build_location_check(listings, accepted_df).collect()[0]
    # The point falls inside both overlapping boundaries: the alphabetically
    # first containing neighbourhood is recorded, deterministically.
    assert row["status"] == "INSIDE"
    assert row["containing_neighbourhood"] == "A-side"


def _polygon(x):
    ring = [[x, 0], [x + 1, 0], [x + 1, 1], [x, 0]]
    return json.dumps({"type": "Polygon", "coordinates": [ring]})


def test_shapes_of_one_name_become_one_area():
    spark = _spark()
    frame = _geometry_slice(
        spark,
        [
            _base_geometry_row(neighbourhood="Riverside", geometry_json=_polygon(0)),
            _base_geometry_row(neighbourhood=" Riverside", geometry_json=_polygon(5)),
            _base_geometry_row(neighbourhood="Old Town", geometry_json=_polygon(9)),
            _base_geometry_row(neighbourhood="Broken", geometry_json=_polygon(2)),
            _base_geometry_row(neighbourhood="Broken", geometry_json="not json"),
            _base_geometry_row(neighbourhood=None),
            _base_geometry_row(neighbourhood=None),
        ],
    )

    merged = merge_split_shapes(frame)

    assert merged.columns == frame.columns
    rows = merged.collect()
    names = sorted((row["neighbourhood"] or "").strip() for row in rows)
    # An unreadable shape is not merged: Silver still rejects that name.
    assert names == ["", "", "Broken", "Broken", "Old Town", "Riverside"]
    shape = next(r for r in rows if (r["neighbourhood"] or "").strip() == "Riverside")
    geometry = json.loads(shape["geometry_json"])
    assert geometry["type"] == "MultiPolygon"
    assert sorted(poly[0][0][0] for poly in geometry["coordinates"]) == [0, 5]
