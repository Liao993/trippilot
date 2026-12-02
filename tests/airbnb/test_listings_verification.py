"""Tests for the F09.3 listings Silver verification and reconciliation.

Two layers, the F09.1/F09.2 suites' pattern:

* Pure tests (no pyspark needed at import time): the expected
  product shapes (97 accepted / 99 rejected columns with their
  contract types) and the allowed reason-code catalogue (the 14
  rule codes plus the two duplicate codes) are derived from the
  contracts, and a malformed output section fails loudly.
* Spark behavior tests (skipped without a live session): fixtures
  are normalized and classified exactly as in the F09.2 suite, then
  verified end to end - reconciliation, uniqueness, required
  fields, reason codes, provenance, determinism - and every broken
  invariant (lost or invented row, duplicate accepted key, unknown
  code, schema or type drift, unexplained rejection, inconsistent
  conflict detail, missing required value) is caught by the
  verifier instead of slipping through.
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
    CONFLICT_COLUMN,
    REJECT_COLUMN,
    WARNING_COLUMN,
    classify_silver_slice,
    duplicate_policy,
    load_validation_rules,
    reason_codes,
)
from src.airbnb.listings_verification import (
    allowed_reason_codes,
    output_column_specs,
    reclassification_is_stable,
    verify_classification,
)

RULES = load_validation_rules()
SILVER_RULES = load_silver_rules()


# ---------------------------------------------------------------------
# Contract-derived verification vocabulary (CI-safe)
# ---------------------------------------------------------------------


def test_expected_product_columns_match_the_contracts():
    expected = output_column_specs(SILVER_RULES, RULES)
    accepted = [name for name, _ in expected["accepted"]]
    rejected = [name for name, _ in expected["rejected"]]
    # 96 Silver contract columns plus the disposition columns.
    assert len(accepted) == 97
    assert len(rejected) == 99
    assert accepted[-1] == WARNING_COLUMN
    assert rejected[-3:] == [REJECT_COLUMN, WARNING_COLUMN, CONFLICT_COLUMN]
    # The shared prefix is the Silver contract order, verbatim.
    assert accepted[:-1] == rejected[:-3]


def test_expected_product_types_carry_the_contract_types():
    expected = output_column_specs(SILVER_RULES, RULES)
    accepted_types = dict(expected["accepted"])
    assert accepted_types["listing_id"] == "string"
    assert accepted_types["price"] == "decimal(10,2)"
    assert accepted_types["latitude"] == "decimal(9,6)"
    assert accepted_types["source_ingested_at_utc"] == "timestamp"
    assert accepted_types["normalization_issues"] == "array<string>"
    assert accepted_types[WARNING_COLUMN] == "array<string>"
    rejected_types = dict(expected["rejected"])
    assert rejected_types[REJECT_COLUMN] == "array<string>"
    assert rejected_types[CONFLICT_COLUMN] == "array<string>"


def test_allowed_reason_codes_are_the_catalogue_plus_duplicates():
    policy = duplicate_policy(RULES)
    assert allowed_reason_codes(RULES) == (
        frozenset(reason_codes(RULES))
        | {
            policy["exact_duplicate"]["reason_code"],
            policy["conflict_duplicate"]["reason_code"],
        }
    )
    assert len(allowed_reason_codes(RULES)) == 16


def test_missing_output_section_fails_loudly():
    rules = copy.deepcopy(RULES)
    rules["output"] = None
    with pytest.raises(ValueError, match="output"):
        output_column_specs(SILVER_RULES, rules)


def test_output_section_must_name_the_disposition_columns():
    rules = copy.deepcopy(RULES)
    del rules["output"]["accepted_extra_columns"][WARNING_COLUMN]
    with pytest.raises(ValueError, match="accepted_extra_columns"):
        output_column_specs(SILVER_RULES, rules)
    rules = copy.deepcopy(RULES)
    rules["output"]["rejected_extra_columns"]["unexpected_column"] = "string"
    with pytest.raises(ValueError, match="rejected_extra_columns"):
        output_column_specs(SILVER_RULES, rules)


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


def _classified(spark, rows):
    silver = _silver_rows(spark, rows)
    accepted, rejected = classify_silver_slice(silver, SILVER_RULES, RULES)
    return silver, accepted, rejected


def _duplicate_base():
    # An exact-duplicate pair under one composite key: identical
    # business values, run-scoped metadata differs (the F09.2 suite's
    # scenario - the earliest ingested row wins).
    return [
        _base_row(
            id="5",
            _run_id="run-early",
            _ingested_at_utc="2026-11-24T00:35:28.959492+00:00",
            _raw_path="/Volumes/trippilot_dev/bronze/landed/listings__sfid-1.csv.gz",
        ),
        _base_row(
            id="5",
            _run_id="run-late",
            _ingested_at_utc="2026-11-25T00:35:28.959492+00:00",
            _raw_path="/Volumes/trippilot_dev/bronze/landed/listings__sfid-1-rerun.csv.gz",
        ),
    ]


def _conflict_base():
    # A conflicting pair under one composite key (both rows id 6): the
    # business price differs, so the whole group is rejected with the
    # differing column recorded.
    return [
        _base_row(
            id="6",
            _run_id="run-early",
            _ingested_at_utc="2026-11-24T00:35:28.959492+00:00",
            _raw_path="/Volumes/trippilot_dev/bronze/landed/listings__sfid-1.csv.gz",
        ),
        _base_row(
            id="6",
            _run_id="run-late",
            _ingested_at_utc="2026-11-25T00:35:28.959492+00:00",
            _raw_path="/Volumes/trippilot_dev/bronze/landed/listings__sfid-1-rerun.csv.gz",
            price="$999.00",
        ),
    ]


def _mixed_fixture():
    return [
        _base_row(id="1"),
        _base_row(id="2", price=None),
        _base_row(id="3", price="$-50.00"),
        _base_row(id="4", room_type="Dorm"),
        *_duplicate_base(),
        *_conflict_base(),
    ]


def test_clean_classification_verifies_with_full_evidence():
    spark = _spark()
    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    evidence = verify_classification(
        spark, silver, accepted, rejected, SILVER_RULES, RULES
    )
    # Row-level reconciliation: 8 input occurrences = 4 accepted +
    # 4 rejected (the rule reject, the superseded exact duplicate
    # and the whole conflicting group of two).
    assert evidence["input_rows"] == 8
    assert evidence["accepted_rows"] == 4
    assert evidence["rejected_rows"] == 4
    assert evidence["distinct_accepted_keys"] == 4
    assert evidence["source_file_ids"] == ["sfid-1"]
    assert evidence["reject_reason_counts"] == {
        "INVALID_PRICE": 1,
        "DUPLICATE_EXACT": 1,
        "DUPLICATE_CONFLICT": 2,
    }
    assert evidence["warning_reason_counts"] == {
        "MISSING_PRICE": 1,
        "UNKNOWN_ROOM_TYPE": 1,
    }
    # In this fixture each rejected row happens to carry exactly one
    # code, so the per-code counts sum to the row count; the overlap
    # case (a row carrying several codes) has its own test below.
    assert all(evidence["checks"].values())


def test_reject_code_counts_overlap_on_multi_code_rows():
    spark = _spark()
    # An exact-duplicate pair whose members also fail a rule: the
    # superseded copy carries INVALID_PRICE and DUPLICATE_EXACT
    # together, so per-code counts overlap on rows and never reduce
    # to record counts.
    rows = _duplicate_base()
    rows[0]["price"] = "$-50.00"
    rows[1]["price"] = "$-50.00"
    silver, accepted, rejected = _classified(spark, rows)
    evidence = verify_classification(
        spark, silver, accepted, rejected, SILVER_RULES, RULES
    )
    assert evidence["accepted_rows"] == 0
    assert evidence["rejected_rows"] == 2
    assert evidence["reject_reason_counts"] == {
        "INVALID_PRICE": 2,
        "DUPLICATE_EXACT": 1,
    }
    # Three code occurrences over two rejected rows - the overlap the
    # verifier keeps separate from the record count.
    assert sum(evidence["reject_reason_counts"].values()) == 3


def test_verification_normalizes_input_column_order():
    spark = _spark()
    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    # Persisted tables can carry a physical column order that differs
    # from the contract's (additive changes append via ALTER TABLE
    # ADD COLUMNS), while the products are written contract-ordered -
    # the verifier must compare in declared order, not the input
    # frame's (the positional multiset reconstruction would otherwise
    # compare mismatched columns).
    shuffled = silver.select(*reversed(silver.columns))
    evidence = verify_classification(
        spark, shuffled, accepted, rejected, SILVER_RULES, RULES
    )
    assert evidence["accepted_rows"] == 4
    assert evidence["rejected_rows"] == 4


def test_malformed_price_stays_accepted_with_both_warning_codes():
    spark = _spark()
    silver, accepted, rejected = _classified(
        spark, [_base_row(id="7", price="$not-a-number")]
    )
    evidence = verify_classification(
        spark, silver, accepted, rejected, SILVER_RULES, RULES
    )
    # The F09.1 no-crash policy converts the malformed money value
    # to null (MISSING_PRICE) plus a normalization issue - the row
    # stays accepted with both warning codes, verified end to end.
    assert evidence["accepted_rows"] == 1
    assert evidence["rejected_rows"] == 0
    assert evidence["warning_reason_counts"] == {
        "MISSING_PRICE": 1,
        "NORMALIZATION_ISSUES": 1,
    }


def test_lost_row_breaks_reconciliation():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    tampered = accepted.where(F.col("listing_id") != "2")
    with pytest.raises(AssertionError, match="Row-level reconciliation failed"):
        verify_classification(spark, silver, tampered, rejected, SILVER_RULES, RULES)


def test_invented_value_breaks_row_level_reconstruction():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    # Same row count, different content: only the multiset
    # reconstruction can catch this.
    tampered = accepted.withColumn("name", F.lit("Invented name"))
    with pytest.raises(AssertionError, match="Row-level reconstruction failed"):
        verify_classification(spark, silver, tampered, rejected, SILVER_RULES, RULES)


def test_duplicate_accepted_key_is_detected():
    spark = _spark()

    # Two fully identical input rows: the classifier accepts one and
    # rejects the other; moving the rejected copy back into the
    # accepted product keeps counts and reconstruction green but
    # violates the unique accepted key invariant.
    silver, accepted, rejected = _classified(spark, [_base_row(), dict(_base_row())])
    smuggled = rejected.select(*accepted.columns)
    tampered_accepted = accepted.union(smuggled)
    empty_rejected = rejected.limit(0)
    with pytest.raises(AssertionError, match="unique composite keys"):
        verify_classification(
            spark, silver, tampered_accepted, empty_rejected, SILVER_RULES, RULES
        )


def test_unknown_reason_code_is_detected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    tampered = accepted.withColumn(WARNING_COLUMN, F.array(F.lit("MYSTERY_CODE")))
    with pytest.raises(AssertionError, match="outside the contract catalogue"):
        verify_classification(spark, silver, tampered, rejected, SILVER_RULES, RULES)


def test_missing_required_value_is_detected():
    spark = _spark()
    from pyspark.sql import functions as F

    # normalization_issues is contract non-nullable but carries no
    # validation rule, so a null slips through classification while
    # the required-fields check must still catch it.
    silver = _silver_rows(spark, [_base_row()]).withColumn(
        "normalization_issues",
        F.lit(None).cast("array<string>"),
    )
    accepted, rejected = classify_silver_slice(silver, SILVER_RULES, RULES)
    assert accepted.count() == 1
    with pytest.raises(AssertionError, match="non-nullable"):
        verify_classification(spark, silver, accepted, rejected, SILVER_RULES, RULES)


def test_unexplained_rejection_is_detected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(
        spark, [_base_row(id="1"), _base_row(id="2", price="$-50.00")]
    )
    tampered = rejected.withColumn(REJECT_COLUMN, F.array().cast("array<string>"))
    with pytest.raises(AssertionError, match="carry no reject reason"):
        verify_classification(spark, silver, accepted, tampered, SILVER_RULES, RULES)


def test_inconsistent_conflict_detail_is_detected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    # The conflicting group keeps its DUPLICATE_CONFLICT codes but
    # loses the differing-column detail.
    tampered = rejected.withColumn(CONFLICT_COLUMN, F.array().cast("array<string>"))
    with pytest.raises(AssertionError, match="disagree between"):
        verify_classification(spark, silver, accepted, tampered, SILVER_RULES, RULES)


def test_missing_product_column_is_detected():
    spark = _spark()
    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    with pytest.raises(AssertionError, match="columns do not match the contracts"):
        verify_classification(
            spark, silver, accepted.drop("price"), rejected, SILVER_RULES, RULES
        )


def test_product_type_drift_is_detected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    tampered = accepted.withColumn("price", F.col("price").cast("string"))
    with pytest.raises(AssertionError, match="the contract declares"):
        verify_classification(spark, silver, tampered, rejected, SILVER_RULES, RULES)


def test_reclassification_is_stable_on_a_clean_slice():
    spark = _spark()
    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    assert reclassification_is_stable(
        spark, silver, accepted, rejected, SILVER_RULES, RULES
    )


def test_reclassification_drift_is_detected():
    spark = _spark()
    from pyspark.sql import functions as F

    silver, accepted, rejected = _classified(spark, _mixed_fixture())
    tampered = accepted.withColumn("name", F.lit("Drifted name"))
    with pytest.raises(AssertionError, match="not stable"):
        reclassification_is_stable(
            spark, silver, tampered, rejected, SILVER_RULES, RULES
        )
