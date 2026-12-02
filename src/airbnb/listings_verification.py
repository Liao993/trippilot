"""Verification and reconciliation of the F09.2 listings validation
products (F09.3).

F09.2 (``src/airbnb/listings_validation.py``) classifies the F09.1
Silver slice into the accepted product and the rejected dispositions,
asserting unique accepted keys and no silent loss before either write.
This module owns the verification stage that follows, exactly the
Unified Build Guide's F09.3 scope - uniqueness, required fields,
source-to-Silver counts and repeatability - as repeatable code, so
the same guarantees can be checked against the persisted products
and not only inside the write path:

* ``verify_classification`` verifies one classification end to end
  at the dataframe level: output schema (names, order, types) against
  the contracts, the row-level reconciliation equation
  (input occurrences = accepted occurrences + rejected occurrences,
  plus an exact multiset reconstruction of the input from the two
  products projected back to the Silver columns), unique accepted
  composite keys, required (contract non-nullable) fields on
  accepted rows, rejected-record traceability (every rejected row
  explains itself with at least one declared reason code),
  reason-code catalogue membership, conflict-detail consistency and
  provenance (every output row's ``source_file_id`` comes from the
  input slice). Reason-code summaries are returned as evidence and
  deliberately kept separate from the record counts - a row can
  carry several codes, so code counts never sum to row counts.
* ``reclassification_is_stable`` re-runs the classification in
  memory and compares the full frames - the repeatability check
  without a second write.
* ``verify_listings_validation_products`` is the read-only
  table-level wrapper: it resolves the slice by landed identity
  exactly like the F09.2 flow, reads the persisted products, proves
  slice isolation (every product row belongs to the selected
  slice) and runs both checks above against the written tables.

The pyspark imports stay inside the functions so CI can import this
module for the pure helpers without pyspark - the bronze_flow.py
pattern.
"""

from typing import Any

from src.airbnb.listings_silver import (
    column_specs,
    load_silver_rules,
    resolve_silver_slice_identity,
)
from src.airbnb.listings_validation import (
    ACCEPTED_TABLE_KEY,
    COMPOSITE_KEY,
    CONFLICT_COLUMN,
    INPUT_TABLE_KEY,
    REJECT_COLUMN,
    REJECTED_TABLE_KEY,
    SILVER_DATASET,
    WARNING_COLUMN,
    classify_silver_slice,
    duplicate_policy,
    load_validation_rules,
    reason_codes,
)
from src.common.control_plane import (
    get_city,
    load_city_registry,
    load_project_config,
)
from src.common.environment import (
    repo_root,
    resolve_table,
    validate_destination,
    validate_run_mode,
)
from src.common.ingestion_manifest import IngestionManifestStore


def output_column_specs(
    silver_rules: dict[str, Any], rules: dict[str, Any]
) -> dict[str, list[tuple[str, str]]]:
    """Expected (name, contract type) per product, contract-derived.

    Pure and CI-safe: the Silver contract supplies the 96 shared
    columns (declared order, declared types) and the validation
    contract's ``output`` section supplies the disposition columns.
    The extras must name exactly the columns the F09.2 write path
    appends, and the rejected product must also carry the accepted
    extras - one definition, checked loudly.
    """
    silver_columns = [
        (spec["name"], spec["type"]) for spec in column_specs(silver_rules)
    ]

    output = rules.get("output")
    if not isinstance(output, dict) or not output:
        raise ValueError("validation contract: 'output' must be a non-empty mapping")

    def _extra_columns(label: str) -> dict[str, str]:
        extra = output.get(label)
        if (
            not isinstance(extra, dict)
            or not extra
            or any(
                not isinstance(name, str)
                or not name.strip()
                or not isinstance(column_type, str)
                or not column_type.strip()
                for name, column_type in extra.items()
            )
        ):
            raise ValueError(
                f"validation contract: output.{label} must be a non-empty "
                "mapping of column name to declared type"
            )
        overlap = sorted(set(extra) & {name for name, _ in silver_columns})
        if overlap:
            raise ValueError(
                f"validation contract: output.{label} re-declares Silver "
                f"columns {overlap}"
            )
        return extra

    accepted_extra = _extra_columns("accepted_extra_columns")
    rejected_extra = _extra_columns("rejected_extra_columns")

    if list(accepted_extra) != [WARNING_COLUMN]:
        raise ValueError(
            "validation contract: accepted_extra_columns must declare "
            f"exactly [{WARNING_COLUMN}] - the F09.2 write path appends "
            "only the warning reasons"
        )
    if list(rejected_extra) != [
        REJECT_COLUMN,
        WARNING_COLUMN,
        CONFLICT_COLUMN,
    ]:
        raise ValueError(
            "validation contract: rejected_extra_columns must declare "
            f"exactly [{REJECT_COLUMN}, {WARNING_COLUMN}, "
            f"{CONFLICT_COLUMN}] - the rejected product carries every "
            "disposition"
        )

    return {
        "accepted": [*silver_columns, *accepted_extra.items()],
        "rejected": [*silver_columns, *rejected_extra.items()],
    }


def allowed_reason_codes(rules: dict[str, Any]) -> frozenset[str]:
    """Every reason code a product row may carry (pure).

    The declared rule codes (reject and warning alike) plus the two
    duplicate-policy codes - a product row carrying anything else is
    drifting from the contract.
    """
    policy = duplicate_policy(rules)
    return frozenset(reason_codes(rules)) | {
        policy["exact_duplicate"]["reason_code"],
        policy["conflict_duplicate"]["reason_code"],
    }


def _contract_dtype(spark, contract_type: str):
    """The Spark DataType a contract type string denotes (probe cast)."""
    from pyspark.sql import functions as F

    return (
        spark.range(1)
        .select(F.lit(None).cast(contract_type).alias("probe"))
        .schema.fields[0]
        .dataType
    )


def _check_product_schema(spark, frame, expected_columns, label: str) -> None:
    """Product columns must match the contracts in name, order, type."""
    fields = frame.schema.fields
    actual_names = [field.name for field in fields]
    expected_names = [name for name, _ in expected_columns]
    if actual_names != expected_names:
        missing = sorted(set(expected_names) - set(actual_names))
        unexpected = sorted(set(actual_names) - set(expected_names))
        raise AssertionError(
            f"{label} columns do not match the contracts (missing: {missing}; "
            f"unexpected: {unexpected}). The write path selects the contract "
            "columns in declared order, so a mismatch means the products "
            "and the contracts drifted."
        )
    for name, contract_type in expected_columns:
        actual = fields[actual_names.index(name)].dataType.simpleString()
        wanted = _contract_dtype(spark, contract_type).simpleString()
        if actual != wanted:
            raise AssertionError(
                f"{label} column {name!r} is {actual}; the contract declares {wanted}"
            )


def _reason_counts(frame, column: str) -> dict[str, int]:
    """Exploded per-code counts over one disposition column (evidence
    only - code counts overlap on rows and never sum to row counts)."""
    from pyspark.sql import functions as F

    if frame.isEmpty():
        return {}
    rows = (
        frame.select(F.explode(F.col(column)).alias("code"))
        .groupBy("code")
        .count()
        .collect()
    )
    return {row["code"]: row["count"] for row in rows}


def verify_classification(
    spark,
    silver_df,
    accepted_df,
    rejected_df,
    silver_rules: dict[str, Any],
    rules: dict[str, Any],
) -> dict[str, Any]:
    """Verify one F09.2 classification end to end (dataframe level).

    Every check raises ``AssertionError`` the moment it fails; a
    returned evidence dict means all checks passed. Row-level
    reconciliation: input occurrences = accepted occurrences +
    rejected occurrences, and the two products projected back to the
    Silver columns reconstruct the input multiset exactly - exact
    duplicate groups contribute their winner (accepted) plus their
    superseded copies (rejected as ``DUPLICATE_EXACT``), conflicting
    groups contribute every row (rejected as ``DUPLICATE_CONFLICT``),
    so duplicates never change the occurrence total, only the
    accepted distinct-key count can fall below the input's.
    """
    from pyspark.sql import functions as F

    specs = column_specs(silver_rules)
    silver_columns = [spec["name"] for spec in specs]
    # Compare in declared contract order: the persisted Silver table's
    # physical column order can differ from the contract's (additive
    # contract changes land via ALTER TABLE ADD COLUMNS and append at
    # the end), while the products are written contract-ordered; the
    # multiset reconstruction is positional and must not see the
    # table's physical layout.
    silver_df = silver_df.select(*silver_columns)

    expected = output_column_specs(silver_rules, rules)
    _check_product_schema(spark, accepted_df, expected["accepted"], "accepted product")
    _check_product_schema(spark, rejected_df, expected["rejected"], "rejected product")

    input_rows = silver_df.count()
    accepted_rows = accepted_df.count()
    rejected_rows = rejected_df.count()
    if accepted_rows + rejected_rows != input_rows:
        raise AssertionError(
            f"Row-level reconciliation failed: {input_rows} input "
            f"occurrences vs {accepted_rows} accepted + {rejected_rows} "
            "rejected - a record was lost or invented."
        )

    recombined = accepted_df.select(*silver_columns).union(
        rejected_df.select(*silver_columns)
    )
    lost = silver_df.exceptAll(recombined).count()
    invented = recombined.exceptAll(silver_df).count()
    if lost or invented:
        raise AssertionError(
            f"Row-level reconstruction failed: {lost} input occurrences "
            f"missing from the products, {invented} product occurrences "
            "absent from the input."
        )

    distinct_keys = accepted_df.select(*COMPOSITE_KEY).distinct().count()
    if distinct_keys != accepted_rows:
        raise AssertionError(
            "Accepted rows must carry unique composite keys "
            f"({accepted_rows} rows, {distinct_keys} distinct keys)."
        )

    required = [spec for spec in specs if not spec["nullable"]]
    condition = None
    for spec in required:
        null_or_blank = F.col(spec["name"]).isNull()
        if spec["type"] == "string":
            null_or_blank = null_or_blank | (F.trim(F.col(spec["name"])) == "")
        condition = null_or_blank if condition is None else condition | null_or_blank
    required_violations = (
        accepted_df.where(condition).count() if condition is not None else 0
    )
    if required_violations:
        raise AssertionError(
            f"{required_violations} accepted rows have null or blank values "
            "in contract-required (non-nullable) columns"
        )

    unexplained = rejected_df.where(F.size(F.col(REJECT_COLUMN)) == 0).count()
    if unexplained:
        raise AssertionError(
            f"{unexplained} rejected rows carry no reject reason - every "
            "rejected record must be explained"
        )

    allowed = allowed_reason_codes(rules)
    emitted = set(_reason_counts(rejected_df, REJECT_COLUMN))
    emitted.update(_reason_counts(accepted_df, WARNING_COLUMN))
    emitted.update(_reason_counts(rejected_df, WARNING_COLUMN))
    unknown = sorted(emitted - allowed)
    if unknown:
        raise AssertionError(
            f"Products carry reason codes outside the contract catalogue: {unknown}"
        )

    conflict_code = duplicate_policy(rules)["conflict_duplicate"]["reason_code"]
    mismatched_conflicts = rejected_df.where(
        (F.size(F.col(CONFLICT_COLUMN)) > 0)
        != F.array_contains(F.col(REJECT_COLUMN), conflict_code)
    ).count()
    if mismatched_conflicts:
        raise AssertionError(
            f"{mismatched_conflicts} rejected rows disagree between "
            f"{CONFLICT_COLUMN} and the {conflict_code} disposition"
        )

    input_file_ids = {
        row["source_file_id"]
        for row in silver_df.select("source_file_id").distinct().collect()
    }
    product_file_ids = {
        row["source_file_id"]
        for row in accepted_df.select("source_file_id")
        .union(rejected_df.select("source_file_id"))
        .distinct()
        .collect()
    }
    foreign = sorted(product_file_ids - input_file_ids)
    if foreign:
        raise AssertionError(
            f"Products carry source_file_id values absent from the input "
            f"slice: {foreign}"
        )

    evidence = {
        "input_rows": input_rows,
        "accepted_rows": accepted_rows,
        "rejected_rows": rejected_rows,
        "distinct_accepted_keys": distinct_keys,
        "required_column_count": len(required),
        "source_file_ids": sorted(input_file_ids),
        "reject_reason_counts": _reason_counts(rejected_df, REJECT_COLUMN),
        "warning_reason_counts": _reason_counts(accepted_df, WARNING_COLUMN),
        "rejected_warning_reason_counts": _reason_counts(rejected_df, WARNING_COLUMN),
        "checks": {
            "schema": True,
            "row_reconciliation": True,
            "row_level_reconstruction": True,
            "unique_accepted_keys": True,
            "required_fields": True,
            "rejected_traceability": True,
            "reason_code_catalogue": True,
            "conflict_detail_consistency": True,
            "provenance": True,
        },
    }
    print(
        f"Verified: {input_rows} input occurrences = {accepted_rows} "
        f"accepted + {rejected_rows} rejected; {distinct_keys} distinct "
        "accepted keys"
    )
    if evidence["reject_reason_counts"]:
        print(f"Reject codes: {evidence['reject_reason_counts']}")
    if evidence["warning_reason_counts"]:
        print(f"Accepted warning codes: {evidence['warning_reason_counts']}")
    return evidence


def reclassification_is_stable(
    spark,
    silver_df,
    accepted_df,
    rejected_df,
    silver_rules: dict[str, Any],
    rules: dict[str, Any],
) -> bool:
    """True when re-classifying reproduces both products exactly.

    The repeatability check: the classification runs again in memory
    and the full frames (every column, multiset semantics) must match
    the products it is compared against - no second write involved.
    """
    accepted_again, rejected_again = classify_silver_slice(
        silver_df, silver_rules, rules
    )
    for label, current, again in (
        ("accepted", accepted_df, accepted_again),
        ("rejected", rejected_df, rejected_again),
    ):
        if current.exceptAll(again).count() or again.exceptAll(current).count():
            raise AssertionError(
                f"Reclassification is not stable: the recomputed {label} "
                "product does not reproduce the current one"
            )
    return True


def current_delta_versions(spark, tables: dict[str, str]) -> dict[str, int | None]:
    """Latest Delta version per table (read-only history probe).

    Evidence helper for the F09.3 runtime check: capturing versions
    before and after a read-only verification proves no write was
    performed. ``tables`` maps a label to the fully qualified table
    name from the environment resolver - never free-form input.
    """
    versions: dict[str, int | None] = {}
    for label, table in tables.items():
        if not isinstance(table, str) or not table.strip():
            raise ValueError(f"table for {label!r} must be a fully qualified name")
        rows = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").collect()
        versions[label] = rows[0]["version"] if rows else None
    return versions


def verify_listings_validation_products(
    spark,
    run_mode: str = "test",
    city_id: str = "toronto",
    source_file_id: str | None = None,
) -> dict[str, Any]:
    """Verify the persisted F09.2 products read-only (one slice).

    Resolves the slice by landed identity exactly like the F09.2
    flow (the unified ingestion manifest's latest successful Bronze
    run for the city/dataset, or an explicit ``source_file_id``),
    proves slice isolation - every product row belongs to the
    selected city/snapshot/source-file slice, the same boundary the
    ``replaceWhere`` writes use - and runs the full dataframe-level
    verification and the reclassification-stability check against
    the written tables. Nothing is written anywhere.
    """
    from pyspark.sql import functions as F

    run_mode = validate_run_mode(run_mode)
    silver_table = resolve_table(INPUT_TABLE_KEY, run_mode)
    accepted_table = validate_destination(
        resolve_table(ACCEPTED_TABLE_KEY, run_mode), run_mode
    )
    rejected_table = validate_destination(
        resolve_table(REJECTED_TABLE_KEY, run_mode), run_mode
    )
    ingestion_manifest_table = resolve_table("ingestion_manifest", run_mode)

    root = repo_root()
    silver_rules = load_silver_rules(root)
    rules = load_validation_rules(root)

    registry = load_city_registry(root)
    project_config = load_project_config(root)
    city = get_city(registry, city_id)
    if city is None or city.get("enabled") is not True:
        raise ValueError(
            f"city {city_id!r} is not registered and enabled in the city registry"
        )

    ingestion_store = IngestionManifestStore(ingestion_manifest_table, spark=spark)
    identity = resolve_silver_slice_identity(
        project_config,
        registry,
        ingestion_store.list_for_city_dataset(city_id, SILVER_DATASET),
        city_id,
        SILVER_DATASET,
        source_file_id,
    )

    silver_df = (
        spark.table(silver_table)
        .where(F.col("city_id") == identity["city_id"])
        .where(F.col("snapshot_date") == identity["snapshot_date"])
        .where(F.col("source_file_id") == identity["source_file_id"])
    )
    if silver_df.isEmpty():
        raise ValueError(
            "The selected Silver slice contains no rows; the ingestion "
            "manifest and the Silver table disagree - run the F09.1 "
            "normalization for this slice first."
        )

    accepted_df = spark.table(accepted_table)
    rejected_df = spark.table(rejected_table)

    in_slice = (
        (F.col("city_id") == identity["city_id"])
        & (F.col("snapshot_date") == identity["snapshot_date"])
        & (F.col("source_file_id") == identity["source_file_id"])
    )
    stray = accepted_df.where(~in_slice).count() + rejected_df.where(~in_slice).count()
    if stray:
        raise AssertionError(
            f"{stray} product rows lie outside the selected slice "
            f"({identity['city_id']} / {identity['snapshot_date']} / "
            f"{identity['source_file_id']}) - slice isolation is broken"
        )

    evidence = verify_classification(
        spark, silver_df, accepted_df, rejected_df, silver_rules, rules
    )
    evidence["deterministic_reclassification"] = reclassification_is_stable(
        spark, silver_df, accepted_df, rejected_df, silver_rules, rules
    )
    evidence.update(
        {
            "run_mode": run_mode,
            "silver_table": silver_table,
            "accepted_table": accepted_table,
            "rejected_table": rejected_table,
            **identity,
        }
    )

    print(f"Silver source:   {silver_table}")
    print(
        f"Selected slice:  {identity['city_id']} / "
        f"{identity['snapshot_date']} / {identity['source_file_id']}"
    )
    print(f"Accepted table:  {accepted_table}")
    print(f"Rejected table:  {rejected_table}")
    print("F09.3 verification passed: all checks green (read-only; no writes).")
    return evidence
