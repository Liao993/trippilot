"""Tests for the F09.2 listings Silver business validation.

Two layers, the F09.1 suite's pattern:

* Pure tests (no pyspark needed at import time): the contract is
  registered in the config gate, declares exactly the evidence-backed
  rules and duplicate policy, and malformed rules/policies fail
  loudly in rule_specs/load_validation_rules.
* Spark behavior tests (skipped without a live session): the bronze
  fixtures from the F09.1 suite are normalized into a Silver slice and
  classified - every reject rule fires exactly once with its code,
  warnings stay accepted, exact duplicates collapse deterministically
  to the documented tie-break winner, conflicting groups are rejected
  with the differing columns recorded, and accepted + rejected always
  reconcile back to the slice.
"""

import copy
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

from src.airbnb.listings_silver import (
    expected_bronze_columns,
    load_silver_rules,
    normalize_listings_bronze,
)
from src.airbnb.listings_validation import (
    ACCEPTED_TABLE_KEY,
    COMPOSITE_KEY,
    CONFLICT_COLUMN,
    REJECT_COLUMN,
    REJECTED_TABLE_KEY,
    VALIDATION_CONTRACT_PATH,
    WARNING_COLUMN,
    classify_silver_slice,
    comparison_columns,
    duplicate_policy,
    load_validation_rules,
    reason_codes,
    rule_specs,
    validated_primary_key,
)
from src.common.environment import resolve_table, resolve_tables
from src.quality.config_validation import CONFIG_FILES, validate_config_files

RULES = load_validation_rules()
SILVER_RULES = load_silver_rules()

EXPECTED_REASON_CODES = (
    "MISSING_LISTING_ID",
    "MISSING_CITY_ID",
    "MISSING_SNAPSHOT_DATE",
    "BRONZE_INVALID",
    "MISSING_PRICE",
    "INVALID_PRICE",
    "MISSING_ACCOMMODATES",
    "INVALID_ACCOMMODATES",
    "MISSING_MIN_NIGHTS",
    "INVALID_MIN_NIGHTS",
    "MISSING_LOCATION",
    "INVALID_REVIEW_SCORE",
    "NORMALIZATION_ISSUES",
    "UNKNOWN_ROOM_TYPE",
)


# ---------------------------------------------------------------------
# Contract and pure-rule behavior (CI-safe)
# ---------------------------------------------------------------------


def test_validation_contract_is_registered_in_config_gate():
    assert CONFIG_FILES.get(VALIDATION_CONTRACT_PATH) == "silver_validation_contract"


def test_all_config_files_pass_gate():
    validate_config_files(ROOT)


def test_rules_declare_expected_reason_codes():
    assert reason_codes(RULES) == EXPECTED_REASON_CODES


def test_duplicate_policy_codes_and_tie_break():
    policy = duplicate_policy(RULES)
    assert policy["exact_duplicate"]["reason_code"] == "DUPLICATE_EXACT"
    assert policy["exact_duplicate"]["action"] == "collapse_deterministic"
    assert policy["conflict_duplicate"]["reason_code"] == "DUPLICATE_CONFLICT"
    assert policy["conflict_duplicate"]["action"] == "reject_group"
    assert policy["exact_duplicate"]["tie_break"] == [
        "source_ingested_at_utc",
        "source_run_id",
        "source_raw_path",
    ]


def test_comparison_columns_exclude_key_and_technical_metadata():
    comparison = comparison_columns(SILVER_RULES, RULES)
    assert len(comparison) == 88
    for column in (
        "city_id",
        "snapshot_date",
        "listing_id",
        *duplicate_policy(RULES)["comparison_exclude_columns"],
    ):
        assert column not in comparison
    assert "price" in comparison


def test_resolver_keys_cover_both_outputs_by_run_mode():
    assert resolve_table(ACCEPTED_TABLE_KEY, "test") == (
        "trippilot_test.silver.airbnb_listings_silver_validated"
    )
    assert resolve_table(REJECTED_TABLE_KEY, "test") == (
        "trippilot_test.silver.airbnb_listings_silver_rejected"
    )
    assert resolve_tables("live")[ACCEPTED_TABLE_KEY] == (
        "trippilot_dev.silver.airbnb_listings_silver_validated"
    )


def _rules_with(code, **overrides):
    rules = copy.deepcopy(RULES)
    for entry in rules["rules"]:
        if entry["reason_code"] == code:
            entry.update(overrides)
            return rules
    raise AssertionError(f"no rule {code!r}")


def test_duplicate_reason_code_is_rejected():
    rules = _rules_with("INVALID_PRICE", reason_code="MISSING_LISTING_ID")
    with pytest.raises(ValueError, match="declared twice"):
        rule_specs(rules)


def test_unknown_check_is_rejected():
    with pytest.raises(ValueError, match="check must be one of"):
        rule_specs(_rules_with("INVALID_PRICE", check="greater_than"))


def test_unknown_severity_is_rejected():
    with pytest.raises(ValueError, match="severity must be one of"):
        rule_specs(_rules_with("INVALID_PRICE", severity="skip"))


def test_empty_fields_are_rejected():
    with pytest.raises(ValueError, match="fields"):
        rule_specs(_rules_with("INVALID_PRICE", fields=[]))


def test_missing_rationale_is_rejected():
    with pytest.raises(ValueError, match="rationale"):
        rule_specs(_rules_with("INVALID_PRICE", rationale=""))


def test_range_rules_need_numeric_bounds():
    with pytest.raises(TypeError, match="params.min must be a number"):
        rule_specs(
            _rules_with("INVALID_REVIEW_SCORE", params={"min": "zero", "max": 5})
        )


def test_vocabulary_rules_need_values():
    with pytest.raises(ValueError, match="params.values"):
        rule_specs(_rules_with("UNKNOWN_ROOM_TYPE", params={}))


def test_unparameterized_check_rejects_params():
    with pytest.raises(ValueError, match="takes no 'params'"):
        rule_specs(_rules_with("INVALID_PRICE", params={"min": 0}))


def test_primary_key_must_be_the_silver_composite_key():
    assert validated_primary_key(RULES) == COMPOSITE_KEY
    rules = copy.deepcopy(RULES)
    rules["primary_key"] = ["listing_id"]
    with pytest.raises(ValueError, match="primary_key"):
        validated_primary_key(rules)


def test_unknown_column_names_fail_the_cross_check():
    rules = _rules_with("INVALID_PRICE", fields=["price_in_eur"])
    with pytest.raises(ValueError, match="does not declare"):
        comparison_columns(SILVER_RULES, rules)


# ---------------------------------------------------------------------
# Spark behavior (skipped without pyspark; run in-session)
# ---------------------------------------------------------------------


def _spark():
    pytest.importorskip("pyspark")
    from pyspark.errors.exceptions.base import PySparkValueError
    from pyspark.sql import SparkSession

    try:
        return SparkSession.builder.getOrCreate()
    except PySparkValueError as exc:
        pytest.skip(f"no live Spark session: {exc}")


def _bronze_slice(spark, rows):
    from pyspark.sql.types import StringType, StructField, StructType

    columns = list(expected_bronze_columns())
    schema = StructType([StructField(name, StringType(), True) for name in columns])
    data = [tuple(row.get(column) for column in columns) for row in rows]
    return spark.createDataFrame(data, schema)


def _base_row(**overrides):
    row = {column: None for column in expected_bronze_columns()}
    row.update(
        {
            "id": "12345",
            "listing_url": "https://airbnb.com/rooms/12345",
            "scrape_id": "20260916052317",
            "last_scraped": "2026-09-14",
            "source": "previous scrape",
            "name": "Cozy downtown loft",
            "host_id": "98765",
            "host_since": "2018-03-01",
            "host_response_rate": "95%",
            "host_acceptance_rate": "100%",
            "host_is_superhost": "t",
            "host_has_profile_pic": "t",
            "host_identity_verified": "f",
            "latitude": "43.705150",
            "longitude": "-79.407900",
            "room_type": "Entire home/apt",
            "accommodates": "4",
            "bedrooms": "2",
            "beds": "3",
            "amenities": '["Wifi", "Kitchen"]',
            "price": "$1,234.50",
            "price_quote_checkin_date": "2026-11-20",
            "price_quote_checkout_date": "2026-11-27",
            "price_quote_total_price": "1234.5000000000001",
            "price_quote_price_per_night": "176.3571428571",
            "price_quote_raw": '{"currency": "CAD"}',
            "minimum_nights": "2",
            "maximum_nights": "1125",
            "minimum_nights_avg_ntm": "2.5",
            "maximum_nights_avg_ntm": "3.1",
            "has_availability": "t",
            "availability_30": "20",
            "availability_365": "123",
            "number_of_reviews": "57",
            "first_review": "2024-01-15",
            "last_review": "2026-09-10",
            "review_scores_rating": "4.92",
            "reviews_per_month": "0.75",
            "license": "STR-2024-0001",
            "instant_bookable": "f",
            "calculated_host_listings_count": "2",
            "_source": "insideairbnb",
            "_city": "toronto",
            "_snapshot_date": "2026-09-16",
            "_raw_path": "/Volumes/trippilot_dev/bronze/landed/listings__sfid-1.csv.gz",
            "_run_id": "run-xyz",
            "_ingested_at_utc": "2026-11-24T00:35:28.959492+00:00",
            "_source_file_id": "sfid-1",
            "_file_hash_sha256": "deadbeef",
            "_quality_status": "valid",
        }
    )
    row.update(overrides)
    return row


def _silver_rows(spark, rows):
    bronze = _bronze_slice(spark, rows)
    return normalize_listings_bronze(
        bronze, SILVER_RULES, currency="CAD", country_name="Canada"
    )


def _classify(spark, rows):
    silver = _silver_rows(spark, rows)
    return classify_silver_slice(silver, SILVER_RULES, RULES)


def _collected(df, column=REJECT_COLUMN):
    return [
        (row["listing_id"], sorted(row[column] or []))
        for row in df.select("listing_id", column).collect()
    ]


def test_valid_row_is_accepted_without_reasons():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row()])
    assert accepted.count() == 1
    assert rejected.count() == 0
    row = accepted.collect()[0]
    assert row["listing_id"] == "12345"
    assert row[WARNING_COLUMN] == []


def test_blank_listing_id_is_rejected():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(id="")])
    assert accepted.count() == 0
    codes = [codes for _, codes in _collected(rejected)]
    assert codes == [["MISSING_LISTING_ID"]]


def test_null_city_id_is_rejected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver = _silver_rows(spark, [_base_row()]).withColumn(
        "city_id", F.lit(None).cast("string")
    )
    accepted, rejected = classify_silver_slice(silver, SILVER_RULES, RULES)
    assert accepted.count() == 0
    assert (
        rejected.where(
            F.array_contains(F.col(REJECT_COLUMN), "MISSING_CITY_ID")
        ).count()
        == 1
    )


def test_negative_price_is_rejected():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(price="$-50.00")])
    assert accepted.count() == 0
    assert _collected(rejected) == [("12345", ["INVALID_PRICE"])]


def test_zero_price_is_rejected():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(price="$0.00")])
    assert accepted.count() == 0
    assert _collected(rejected) == [("12345", ["INVALID_PRICE"])]


def test_null_price_stays_accepted_with_warning():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(price=None)])
    assert accepted.count() == 1
    assert rejected.count() == 0
    row = accepted.collect()[0]
    assert row[WARNING_COLUMN] == ["MISSING_PRICE"]


def test_review_score_boundaries():
    spark = _spark()
    accepted, _ = _classify(
        spark,
        [
            _base_row(id="1", review_scores_rating="0.00"),
            _base_row(id="2", review_scores_rating="5.00"),
        ],
    )
    assert accepted.count() == 2
    _, rejected = _classify(
        spark,
        [
            _base_row(id="3", review_scores_rating="5.01"),
            _base_row(id="4", review_scores_rating="-0.01"),
        ],
    )
    assert sorted(_collected(rejected)) == [
        ("3", ["INVALID_REVIEW_SCORE"]),
        ("4", ["INVALID_REVIEW_SCORE"]),
    ]


def test_zero_capacity_and_nights_are_rejected():
    spark = _spark()
    _, rejected = _classify(
        spark,
        [
            _base_row(id="1", accommodates="0"),
            _base_row(id="2", minimum_nights="0"),
        ],
    )
    assert sorted(_collected(rejected)) == [
        ("1", ["INVALID_ACCOMMODATES"]),
        ("2", ["INVALID_MIN_NIGHTS"]),
    ]


def test_missing_location_is_rejected():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(latitude=None)])
    assert accepted.count() == 0
    assert _collected(rejected) == [("12345", ["MISSING_LOCATION"])]


def test_bronze_invalid_row_is_rejected():
    spark = _spark()
    # The bronze row-quality verdict is carried through verbatim by
    # F09.1; the fixture's status column drives it, not the raw id.
    accepted, rejected = _classify(
        spark, [_base_row(_quality_status="missing_required_fields")]
    )
    assert accepted.count() == 0
    assert _collected(rejected) == [("12345", ["BRONZE_INVALID"])]


def test_normalization_issue_stays_accepted_with_warning():
    spark = _spark()
    # The live toronto slice's single issue: maximum_nights_avg_ntm
    # overflows its declared decimal(10,2) type.
    accepted, rejected = _classify(
        spark, [_base_row(maximum_nights_avg_ntm="2147483647.0")]
    )
    assert rejected.count() == 0
    assert accepted.count() == 1
    assert accepted.collect()[0][WARNING_COLUMN] == ["NORMALIZATION_ISSUES"]


def test_unknown_room_type_stays_accepted_with_warning():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(room_type="Dorm")])
    assert rejected.count() == 0
    assert accepted.collect()[0][WARNING_COLUMN] == ["UNKNOWN_ROOM_TYPE"]


def test_multiple_failures_carry_all_reason_codes():
    spark = _spark()
    accepted, rejected = _classify(
        spark,
        [_base_row(price="$-50.00", latitude=None, review_scores_rating="9.99")],
    )
    assert accepted.count() == 0
    assert _collected(rejected) == [
        (
            "12345",
            ["INVALID_PRICE", "INVALID_REVIEW_SCORE", "MISSING_LOCATION"],
        )
    ]


def _duplicate_base(**second_overrides):
    first = _base_row(
        _run_id="run-early",
        _ingested_at_utc="2026-11-24T00:35:28.959492+00:00",
        _raw_path="/Volumes/trippilot_dev/bronze/landed/listings__sfid-1.csv.gz",
    )
    second_row = _base_row(
        _run_id="run-late",
        _ingested_at_utc="2026-11-25T00:35:28.959492+00:00",
        _raw_path="/Volumes/trippilot_dev/bronze/landed/listings__sfid-1-rerun.csv.gz",
    )
    second_row.update(second_overrides)
    return [first, second_row]


def test_exact_duplicates_collapse_to_deterministic_winner():
    spark = _spark()
    accepted, rejected = _classify(spark, _duplicate_base())
    # Identical business values, run-scoped metadata differs: the
    # earliest ingested row wins, the superseded copy is rejected.
    assert accepted.count() == 1
    assert accepted.collect()[0]["source_run_id"] == "run-early"
    assert _collected(rejected) == [("12345", ["DUPLICATE_EXACT"])]


def test_exact_duplicates_failing_a_rule_reject_both():
    spark = _spark()
    # Both copies fail the same rule identically (the kwargs would
    # otherwise change only the second row and make it a conflict).
    rows = _duplicate_base()
    rows[0]["price"] = "$-50.00"
    rows[1]["price"] = "$-50.00"
    accepted, rejected = _classify(spark, rows)
    assert accepted.count() == 0
    assert rejected.count() == 2
    codes = sorted(code for _, codes in _collected(rejected) for code in codes)
    # Both copies carry the rule failure; the superseded copy also
    # carries the duplicate disposition - no accepted rows either way.
    assert codes == ["DUPLICATE_EXACT", "INVALID_PRICE", "INVALID_PRICE"]


def test_conflicting_duplicates_reject_the_whole_group():
    spark = _spark()
    rows = _duplicate_base()
    rows[1]["price"] = "$999.00"
    accepted, rejected = _classify(spark, rows)
    assert accepted.count() == 0
    assert rejected.count() == 2
    conflicts = [
        (row["listing_id"], sorted(row[REJECT_COLUMN]), row[CONFLICT_COLUMN])
        for row in rejected.collect()
    ]
    for listing_id, codes, conflict_columns in conflicts:
        assert listing_id == "12345"
        assert codes == ["DUPLICATE_CONFLICT"]
        assert conflict_columns == ["price"]


def test_conflict_detail_names_only_the_differring_column():
    spark = _spark()
    rows = _duplicate_base()
    rows[1]["name"] = "Rival downtown loft"
    accepted, rejected = _classify(spark, rows)
    assert accepted.count() == 0
    conflict_columns = {tuple(row[CONFLICT_COLUMN]) for row in rejected.collect()}
    assert conflict_columns == {("name",)}


def test_classification_reconciles_and_keys_are_unique():
    spark = _spark()
    rows = [
        _base_row(id="1"),
        _base_row(id="2", price=None),
        _base_row(id="3", price="$-50.00"),
        _base_row(id="4", room_type="Dorm"),
        _base_row(id="5", latitude=None),
    ]
    rows.append(
        {
            **rows[0],
            "_run_id": "run-late",
            "_ingested_at_utc": "2026-11-26T00:00:00+00:00",
        }
    )
    accepted, rejected = _classify(spark, rows)
    assert accepted.count() + rejected.count() == len(rows)
    assert accepted.select(*COMPOSITE_KEY).distinct().count() == accepted.count()
    accepted_ids = sorted(
        row["listing_id"] for row in accepted.select("listing_id").collect()
    )
    rejected_ids = sorted(
        row["listing_id"] for row in rejected.select("listing_id").collect()
    )
    # The duplicate of row 1 collapses (one accepted winner, one
    # DUPLICATE_EXACT rejection); the price-null and Dorm rows stay
    # accepted with warnings; the negative-price and missing-location
    # rows are rejected.
    assert accepted_ids == ["1", "2", "4"]
    assert rejected_ids == ["1", "3", "5"]
    assert _collected(rejected)[0] == (
        "1",
        ["DUPLICATE_EXACT"],
    )


def test_classification_is_deterministic():
    spark = _spark()
    rows = _duplicate_base() + [_base_row(id="9", price="$-50.00")]
    first = _classify(spark, rows)
    second = _classify(spark, rows)
    a1, r1 = first
    a2, r2 = second
    assert sorted(_collected(a1, WARNING_COLUMN)) == sorted(
        _collected(a2, WARNING_COLUMN)
    )
    assert sorted(_collected(r1)) == sorted(_collected(r2))


def test_null_snapshot_date_is_rejected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver = _silver_rows(spark, [_base_row()]).withColumn(
        "snapshot_date", F.lit(None).cast("string")
    )
    accepted, rejected = classify_silver_slice(silver, SILVER_RULES, RULES)
    assert accepted.count() == 0
    assert (
        rejected.where(
            F.array_contains(F.col(REJECT_COLUMN), "MISSING_SNAPSHOT_DATE")
        ).count()
        == 1
    )


def test_null_accommodates_stays_accepted_with_warning():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(accommodates=None)])
    assert rejected.count() == 0
    assert accepted.count() == 1
    assert accepted.collect()[0][WARNING_COLUMN] == ["MISSING_ACCOMMODATES"]


def test_null_minimum_nights_stays_accepted_with_warning():
    spark = _spark()
    accepted, rejected = _classify(spark, [_base_row(minimum_nights=None)])
    assert rejected.count() == 0
    assert accepted.count() == 1
    assert accepted.collect()[0][WARNING_COLUMN] == ["MISSING_MIN_NIGHTS"]


def test_input_slice_schema_mismatch_is_rejected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver = _silver_rows(spark, [_base_row()]).withColumn(
        "unexpected_column", F.lit("x")
    )
    with pytest.raises(ValueError, match="does not match the F09.1 Silver contract"):
        classify_silver_slice(silver, SILVER_RULES, RULES)
