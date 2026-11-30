"""Business validation, exclusions and deduplication for the listings
Silver product (F09.2).

F09.1 (``src/airbnb/listings_silver.py``) projects every Bronze row
into the typed Silver shape and guarantees nothing is filtered there.
This module owns the classification that follows, driven by the
versioned contract ``contracts/airbnb/silver_listings_validation.yml``:

* Every rule is evaluated as a reusable Spark expression built from
  the contract entry - a stable reason code, a severity and an
evidence-backed boundary. ``reject`` rules exclude a row from the
  accepted product (it lands in the rejected table with its codes);
  ``warning`` rules keep the row accepted with the codes recorded in
  ``validation_warning_reasons``.
* The duplicate policy compares business values within a composite-
  key group (every Silver column except the run/file-scoped technical
  metadata): an exact-duplicate group collapses to one deterministic
  winner by the contract's documented tie-break, with the superseded
copies rejected as ``DUPLICATE_EXACT``; a group with differing
  business values is rejected entirely as ``DUPLICATE_CONFLICT`` with
  the differing column names recorded - no arbitrary winners, ever.
* The accepted product is asserted to carry unique composite keys and
  accepted + rejected rows are asserted to reconcile back to the
  F09.1 slice row count before anything is written: no silent loss,
  and no reliance on Delta MERGE to deduplicate source rows.
* The classification is deterministic - rerunning the same slice
  replaces both outputs with identical data.

The slice is selected by landed identity exactly like F09.1 (the
unified ingestion manifest's latest successful Bronze run for the
city/dataset, or an explicit ``source_file_id``), and both outputs
are written with the same atomic ``replaceWhere`` city/snapshot
boundary Bronze and Silver use.

The pyspark imports stay inside the functions so CI can import this
module for the pure helpers without pyspark - the bronze_flow.py /
listings_silver.py pattern.
"""

from typing import Any

from src.airbnb.ingestion import write_snapshot
from src.airbnb.listings_silver import (
    column_specs,
    load_silver_rules,
    resolve_silver_slice_identity,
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
from src.quality.contract_loader import get_table_rules, load_contract

VALIDATION_CONTRACT_PATH = "contracts/airbnb/silver_listings_validation.yml"
VALIDATION_RULES_KEY = "silver_listings_validation"
SILVER_DATASET = "listings"
INPUT_TABLE_KEY = "listings_silver"
ACCEPTED_TABLE_KEY = "listings_silver_validated"
REJECTED_TABLE_KEY = "listings_silver_rejected"

# The composite key shared with the F09.1 contract (its primary_key).
COMPOSITE_KEY = ("city_id", "snapshot_date", "listing_id")

# Output disposition columns (declared in the contract's output
# section; appended to the 96 Silver contract columns).
WARNING_COLUMN = "validation_warning_reasons"
REJECT_COLUMN = "reject_reasons"
CONFLICT_COLUMN = "duplicate_conflict_columns"


def validated_primary_key(rules: dict[str, Any]) -> tuple[str, ...]:
    """Return the contract's primary key, checked against the Silver key."""
    primary_key = rules.get("primary_key")
    if list(primary_key or []) != list(COMPOSITE_KEY):
        raise ValueError(
            "validation contract primary_key must be the Silver composite "
            f"key {list(COMPOSITE_KEY)}, got {primary_key!r}"
        )
    return COMPOSITE_KEY


def load_validation_rules(repo_root_dir: Any = None) -> dict[str, Any]:
    """Load and structurally check the validation contract rules."""
    contract = load_contract(
        (repo_root_dir or repo_root()) / VALIDATION_CONTRACT_PATH
    )
    rules = get_table_rules(contract, VALIDATION_RULES_KEY)
    rule_specs(rules)
    duplicate_policy(rules)
    validated_primary_key(rules)
    return rules


def rule_specs(rules: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the contract's rule entries in declared order, validated.

    Pure and CI-safe: every rule must declare a unique non-empty
    reason code, a known severity, a known check type, a non-empty
    field list, a non-empty rationale and - for the parameterized
    checks - well-formed params. Fails loudly on a malformed contract
    instead of at Spark time.
    """
    from src.quality.config_validation import (
        VALIDATION_CHECK_VALUES,
        VALIDATION_SEVERITY_VALUES,
    )

    raw_rules = rules.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ValueError("validation contract: 'rules' must be a non-empty list")

    specs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw_rules:
        if not isinstance(entry, dict):
            raise TypeError(
                f"validation rule entry must be a mapping: {entry!r}"
            )
        code = entry.get("reason_code")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(
                f"validation rule needs a non-empty 'reason_code': {entry!r}"
            )
        if code in seen:
            raise ValueError(
                f"validation rule reason_code declared twice: {code!r}"
            )
        seen.add(code)

        if entry.get("severity") not in VALIDATION_SEVERITY_VALUES:
            raise ValueError(
                f"validation rule {code!r}: severity must be one of "
                f"{sorted(VALIDATION_SEVERITY_VALUES)}"
            )
        if entry.get("check") not in VALIDATION_CHECK_VALUES:
            raise ValueError(
                f"validation rule {code!r}: check must be one of "
                f"{sorted(VALIDATION_CHECK_VALUES)}, got {entry.get('check')!r}"
            )
        fields = entry.get("fields")
        if (
            not isinstance(fields, list)
            or not fields
            or any(not isinstance(field, str) or not field.strip() for field in fields)
        ):
            raise ValueError(
                f"validation rule {code!r}: 'fields' must be a non-empty "
                "list of column names"
            )

        _validated_params(code, entry["check"], entry.get("params"))

        rationale = entry.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError(
                f"validation rule {code!r}: 'rationale' must be a non-empty "
                "string"
            )
        specs.append(entry)
    return specs


def _validated_params(
    code: str, check: str, params: Any
) -> dict[str, Any] | None:
    """Validate a rule's params for its check type (pure)."""
    if check == "range":
        if not isinstance(params, dict):
            raise ValueError(
                f"validation rule {code!r}: range checks need a 'params' "
                "mapping with numeric 'min'/'max'"
            )
        minimum = params.get("min")
        maximum = params.get("max")
        for name, value in (("min", minimum), ("max", maximum)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(
                    f"validation rule {code!r}: range params.{name} must "
                    "be a number"
                )
        if minimum > maximum:
            raise ValueError(
                f"validation rule {code!r}: range params.min must not "
                "exceed params.max"
            )
        return params
    if check == "vocabulary":
        values = params.get("values") if isinstance(params, dict) else None
        if (
            not isinstance(values, list)
            or not values
            or any(
                not isinstance(value, str) or not value.strip() for value in values
            )
        ):
            raise ValueError(
                f"validation rule {code!r}: vocabulary checks need "
                "'params.values' as a non-empty list of non-blank strings"
            )
        return params
    if params is not None:
        raise ValueError(
            f"validation rule {code!r}: check {check!r} takes no 'params'"
        )
    return None


def duplicate_policy(rules: dict[str, Any]) -> dict[str, Any]:
    """Return the validated duplicate-policy section (pure)."""
    policy = rules.get("duplicate_policy")
    if not isinstance(policy, dict) or not policy:
        raise ValueError(
            "validation contract: 'duplicate_policy' must be a non-empty "
            "mapping"
        )

    def _nonempty_column_list(value: Any, where: str) -> None:
        if (
            not isinstance(value, list)
            or not value
            or any(not isinstance(column, str) or not column.strip() for column in value)
        ):
            raise ValueError(
                f"validation contract: {where} must be a non-empty list of "
                "column names"
            )

    _nonempty_column_list(
        policy.get("comparison_exclude_columns"),
        "duplicate_policy.comparison_exclude_columns",
    )

    exact = policy.get("exact_duplicate")
    if not isinstance(exact, dict):
        raise ValueError(
            "validation contract: duplicate_policy.exact_duplicate must "
            "be a mapping"
        )
    for key in ("reason_code", "action"):
        if not isinstance(exact.get(key), str) or not exact[key].strip():
            raise ValueError(
                f"validation contract: exact_duplicate.{key} must be a "
                "non-empty string"
            )
    _nonempty_column_list(
        exact.get("tie_break"),
        "duplicate_policy.exact_duplicate.tie_break (ordered)",
    )

    conflict = policy.get("conflict_duplicate")
    if not isinstance(conflict, dict):
        raise ValueError(
            "validation contract: duplicate_policy.conflict_duplicate "
            "must be a mapping"
        )
    for key in ("reason_code", "action"):
        if not isinstance(conflict.get(key), str) or not conflict[key].strip():
            raise ValueError(
                f"validation contract: conflict_duplicate.{key} must be "
                "a non-empty string"
            )
    return policy


def reason_codes(rules: dict[str, Any]) -> tuple[str, ...]:
    """The declared rule reason codes, in contract order."""
    return tuple(spec["reason_code"] for spec in rule_specs(rules))


def _cross_check_columns(silver_columns: list[str], rules: dict[str, Any]) -> None:
    """Fail loudly when the validation contract names an unknown column."""
    known = set(silver_columns)
    named = set(COMPOSITE_KEY)
    for spec in rule_specs(rules):
        named.update(spec["fields"])
    policy = duplicate_policy(rules)
    named.update(policy["comparison_exclude_columns"])
    named.update(policy["exact_duplicate"]["tie_break"])
    unknown = sorted(named - known)
    if unknown:
        raise ValueError(
            "validation contract names columns the Silver contract does "
            f"not declare: {unknown}"
        )


def comparison_columns(
    silver_rules: dict[str, Any], rules: dict[str, Any]
) -> tuple[str, ...]:
    """Business-value comparison columns for duplicate grouping.

    Every Silver contract column except the composite key itself and
    the run/file-scoped technical metadata the duplicate policy
    excludes (constant within a single-source-file slice).
    """
    silver_columns = [spec["name"] for spec in column_specs(silver_rules)]
    _cross_check_columns(silver_columns, rules)
    excluded = set(COMPOSITE_KEY) | set(
        duplicate_policy(rules)["comparison_exclude_columns"]
    )
    return tuple(
        column for column in silver_columns if column not in excluded
    )


def _check_condition(spec: dict[str, Any]):
    """One boolean Spark expression - true when the rule is VIOLATED."""
    from pyspark.sql import functions as F

    check = spec["check"]
    fields = spec["fields"]

    def col(name: str):
        return F.col(name)

    if check == "required":
        # Any named field null or blank violates the rule.
        missing = [col(f).isNull() | (F.trim(col(f)) == "") for f in fields]
        result = missing[0]
        for extra in missing[1:]:
            result = result | extra
        return result
    if check == "bronze_status_valid":
        # Null or any value other than 'valid' violates the rule.
        return (
            col(fields[0]).isNull()
            | (F.trim(col(fields[0])) != "valid")
        )
    if check == "not_null":
        result = col(fields[0]).isNull()
        for extra in fields[1:]:
            result = result | col(extra).isNull()
        return result
    if check == "positive":
        # A present value at or below zero violates the rule; a null
        # value is a separate (warning) rule's business, never this one.
        result = col(fields[0]).isNotNull() & (col(fields[0]) <= F.lit(0))
        for extra in fields[1:]:
            result = result | (
                col(extra).isNotNull() & (col(extra) <= F.lit(0))
            )
        return result
    if check == "all_not_null":
        # Any named field null violates the rule.
        result = col(fields[0]).isNull()
        for extra in fields[1:]:
            result = result | col(extra).isNull()
        return result
    if check == "range":
        params = spec["params"]
        value = col(fields[0])
        return value.isNotNull() & (
            (value < F.lit(params["min"])) | (value > F.lit(params["max"]))
        )
    if check == "array_empty":
        # A non-empty array violates the rule; a null array does not
        # (the normalization contract declares it not nullable).
        return F.coalesce(F.size(col(fields[0])) > 0, F.lit(False))
    if check == "vocabulary":
        # A present value outside the declared vocabulary violates the
        # rule; a null value does not (null handling is its own rule's
        # business, and room_type is never blank after normalization).
        value = F.trim(col(fields[0]))
        return value.isNotNull() & ~value.isin(*spec["params"]["values"])
    raise ValueError(f"unknown check type {check!r}")


def build_disposition_columns(rules: dict[str, Any]):
    """Return (reject, warning) Spark arrays of reason-code literals."""
    from pyspark.sql import functions as F

    specs = rule_specs(rules)

    def codes_column(severity: str):
        entries = [
            F.when(_check_condition(spec), F.lit(spec["reason_code"]))
            for spec in specs
            if spec["severity"] == severity
        ]
        if not entries:
            return F.array().cast("array<string>")
        return F.filter(
            F.array(*entries), lambda code: code.isNotNull()
        )

    return codes_column("reject"), codes_column("warning")


def _conflict_column_detail(conflict_df, comparison_cols):
    """Per-group array of comparison columns whose values differ.

    Runs only on the (rare) conflicting groups: a column differs when
    its group holds more than one distinct value, with nulls compared
    structurally (a struct keeps null distinct from any value).
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    window = Window.partitionBy(*COMPOSITE_KEY)
    flags = [
        F.when(
            F.size(F.collect_set(F.col(column)).over(window)) > 1,
            F.lit(column),
        )
        for column in comparison_cols
    ]
    return conflict_df.withColumn(
        CONFLICT_COLUMN,
        F.filter(F.array(*flags), lambda name: name.isNotNull()),
    )


def apply_duplicate_policy(silver_df, rules: dict[str, Any], comparison_cols):
    """Annotate one Silver slice with its duplicate dispositions.

    Adds ``_duplicate_reasons`` (the row's DUPLICATE_* codes, empty
    when it is not part of a duplicate group or is the exact group's
    deterministic winner) and ``duplicate_conflict_columns`` (the
    differing business-value columns, non-empty only on conflicting
    groups). Technical window helpers are dropped before returning.
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    policy = duplicate_policy(rules)
    exact = policy["exact_duplicate"]
    conflict = policy["conflict_duplicate"]
    tie_break = exact["tie_break"]

    window = Window.partitionBy(*COMPOSITE_KEY)
    business = F.struct(
        *[F.col(column) for column in comparison_cols]
    )
    winner_order = Window.partitionBy(*COMPOSITE_KEY).orderBy(
        *[F.col(column).asc_nulls_last() for column in tie_break]
    )
    annotated = (
        silver_df.withColumn(
            "_n_versions", F.size(F.collect_set(business).over(window))
        )
        .withColumn("_group_size", F.count(F.lit(1)).over(window))
        .withColumn("_dup_rank", F.row_number().over(winner_order))
        .withColumn(
            "_duplicate_reasons",
            F.when(
                (F.col("_group_size") > 1)
                & (F.col("_n_versions") == 1)
                & (F.col("_dup_rank") > 1),
                F.array(F.lit(exact["reason_code"])),
            ).otherwise(F.array().cast("array<string>")),
        )
    )

    conflict_mask = F.col("_n_versions") > 1
    conflict_rows = annotated.where(conflict_mask)
    if not conflict_rows.isEmpty():
        detail = (
            _conflict_column_detail(conflict_rows, comparison_cols)
            .select(*COMPOSITE_KEY, CONFLICT_COLUMN)
            .dropDuplicates(COMPOSITE_KEY)
        )
        annotated = (
            annotated.join(detail, list(COMPOSITE_KEY), "left")
            .withColumn(
                CONFLICT_COLUMN,
                F.coalesce(F.col(CONFLICT_COLUMN), F.array().cast("array<string>")),
            )
        )
    else:
        annotated = annotated.withColumn(
            CONFLICT_COLUMN, F.array().cast("array<string>")
        )

    annotated = annotated.withColumn(
        "_duplicate_reasons",
        F.when(
            conflict_mask, F.array(F.lit(conflict["reason_code"]))
        ).otherwise(F.col("_duplicate_reasons")),
    )

    return annotated.drop("_n_versions", "_group_size", "_dup_rank")


def classify_silver_slice(
    silver_df,
    silver_rules: dict[str, Any],
    rules: dict[str, Any],
):
    """Split one F09.1 Silver slice into accepted and rejected products.

    Returns ``(accepted_df, rejected_df)``: the accepted frame carries
    the 96 Silver contract columns plus ``validation_warning_reasons``;
    the rejected frame carries them plus ``reject_reasons`` and
    ``duplicate_conflict_columns``. Classification is complete (the
    two frames partition the input) and deterministic.
    """
    from pyspark.sql import functions as F

    silver_columns = [spec["name"] for spec in column_specs(silver_rules)]
    if set(silver_df.columns) != set(silver_columns):
        missing = sorted(set(silver_columns) - set(silver_df.columns))
        extra = sorted(set(silver_df.columns) - set(silver_columns))
        raise ValueError(
            "The input slice does not match the F09.1 Silver contract; "
            f"missing: {missing}; unexpected: {extra}. The classification "
            "runs on the normalized Silver product only."
        )

    comparison = comparison_columns(silver_rules, rules)
    reject_column, warning_column = build_disposition_columns(rules)

    df = silver_df.withColumn("_rule_rejects", reject_column).withColumn(
        WARNING_COLUMN, warning_column
    )
    df = apply_duplicate_policy(df, rules, comparison)
    df = df.withColumn(
        REJECT_COLUMN,
        F.concat(F.col("_rule_rejects"), F.col("_duplicate_reasons")),
    )

    accepted = df.where(F.size(F.col(REJECT_COLUMN)) == 0).select(
        *silver_columns, WARNING_COLUMN
    )
    rejected = df.where(F.size(F.col(REJECT_COLUMN)) > 0).select(
        *silver_columns, REJECT_COLUMN, WARNING_COLUMN, CONFLICT_COLUMN
    )
    return accepted, rejected


def run_listings_validation(
    spark,
    run_mode: str = "test",
    city_id: str = "toronto",
    source_file_id: str | None = None,
) -> dict[str, Any]:
    """Run the complete F09.2 classification over one Silver slice.

    Resolves every destination through the environment resolver (test
    mode can only touch ``trippilot_test``), selects the F09.1 Silver
    slice by the same landed identity the normalization used,
    classifies it under the validation contract, asserts the unique-
    accepted-key and no-silent-loss guarantees, and atomically
    replaces the matching city/snapshot slices of the accepted and
    rejected products. Rerunning the same slice replaces both with
    identical data - the output is deterministic.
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
            f"city {city_id!r} is not registered and enabled in the city "
            "registry"
        )

    ingestion_store = IngestionManifestStore(
        ingestion_manifest_table, spark=spark
    )
    ingestion_rows = ingestion_store.list_for_city_dataset(
        city_id, SILVER_DATASET
    )
    identity = resolve_silver_slice_identity(
        project_config,
        registry,
        ingestion_rows,
        city_id,
        SILVER_DATASET,
        source_file_id,
    )

    print(f"Silver source:   {silver_table}")
    print(
        f"Selected slice:  {identity['city_id']} / "
        f"{identity['snapshot_date']} / {identity['source_file_id']}"
    )
    print(f"Accepted target:  {accepted_table}")
    print(f"Rejected target:  {rejected_table}")

    silver_df = (
        spark.table(silver_table)
        .where(F.col("city_id") == identity["city_id"])
        .where(F.col("snapshot_date") == identity["snapshot_date"])
        .where(F.col("source_file_id") == identity["source_file_id"])
    )

    silver_rows = silver_df.count()
    if silver_rows == 0:
        raise ValueError(
            "The selected Silver slice contains no rows; the ingestion "
            "manifest and the Silver table disagree - run the F09.1 "
            "normalization for this slice first."
        )

    accepted_df, rejected_df = classify_silver_slice(
        silver_df, silver_rules, rules
    )

    accepted_rows = accepted_df.count()
    rejected_rows = rejected_df.count()
    if accepted_rows + rejected_rows != silver_rows:
        raise AssertionError(
            f"Disposition must account for every Silver row ({silver_rows} "
            f"in, {accepted_rows} accepted + {rejected_rows} rejected) - "
            "no silent loss."
        )
    distinct_keys = accepted_df.select(*COMPOSITE_KEY).distinct().count()
    if distinct_keys != accepted_rows:
        raise AssertionError(
            "Accepted rows must carry unique composite keys "
            f"({accepted_rows} rows, {distinct_keys} distinct keys); "
            "deduplication failed - refusing to write."
        )

    write_snapshot(
        accepted_df,
        accepted_table,
        identity["city_id"],
        identity["snapshot_date"],
        "city_id",
        "snapshot_date",
    )
    write_snapshot(
        rejected_df,
        rejected_table,
        identity["city_id"],
        identity["snapshot_date"],
        "city_id",
        "snapshot_date",
    )

    reason_counts: dict[str, int] = {}
    if rejected_rows:
        rows = (
            rejected_df.select(F.explode(F.col(REJECT_COLUMN)).alias("code"))
            .groupBy("code")
            .count()
            .collect()
        )
        reason_counts = {row["code"]: row["count"] for row in rows}

    print(
        f"Classified {silver_rows} Silver rows: {accepted_rows} accepted, "
        f"{rejected_rows} rejected."
    )
    if reason_counts:
        print(f"Reject/disposition codes: {reason_counts}")

    return {
        "run_mode": run_mode,
        "silver_table": silver_table,
        "accepted_table": accepted_table,
        "rejected_table": rejected_table,
        **identity,
        "silver_rows": silver_rows,
        "accepted_rows": accepted_rows,
        "rejected_rows": rejected_rows,
        "reason_counts": reason_counts,
        "accepted_df": accepted_df,
        "rejected_df": rejected_df,
    }
