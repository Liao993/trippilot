"""Neighbourhood reference & geometry Silver product (F10.2).

Combines the two Bronze representations of the official neighbourhood
snapshot - the list (``neighbourhoods.csv`` -> Bronze
``airbnb_neighbourhoods_bronze``) and the boundary shapes
(``neighbourhoods.geojson`` -> Bronze
``airbnb_neighbourhood_geometry_bronze``) - into ONE validated Silver
reference driven by the versioned contract
``contracts/airbnb/silver_neighbourhoods.yml``:

* The accepted product carries one row per (city_id, snapshot_date,
  neighbourhood): the trimmed official name, a stable
  ``neighbourhood_key``, the group (null when blank), the boundary
  kept whole as GeoJSON, the geodesic area in km2 from Databricks
  spatial SQL (``st_area(st_geogfromgeojson(...))``), and lineage to
  BOTH Bronze sources.
* The rejected product carries every input row that cannot be keyed,
  paired or parsed (reason codes MISSING_NAME, DUPLICATE_NAME,
  NAME_NOT_IN_GEOMETRY, GEOMETRY_NOT_IN_LIST, INVALID_GEOMETRY) with
  the lineage of the side it came from. No silent loss: every row of
  each input appears either as part of exactly one accepted pair (an
  accepted row consumes one row from each side) or as one rejected
  row - asserted per side before any write.
* A read-only location check product (``airbnb_listing_location_check``)
  records, for every validated F09 listing, whether its
  latitude/longitude point falls inside the boundary of its stated
  ``neighbourhood_cleansed`` and which neighbourhood actually
  contains it (INSIDE / OUTSIDE_STATED / NO_COORDINATES /
  UNKNOWN_NEIGHBOURHOOD). It is a warning product: it reads the F09.2
  validated listings and never modifies or filters them.

Pairing policy (deterministic, no arbitrary winners): only rows that
pass name presence and per-side uniqueness can pair, on the trimmed
name within the same city/snapshot slice. A duplicated name rejects
every copy on the duplicated side, and a clean row whose only pairing
would be ambiguous (the name is duplicated on the OTHER side) or
unusable (the single matching feature cannot be parsed) is rejected
with the same reason code family - the geometry side's failure
propagates to its unpaired list partner.

The spatial functions (``st_geomfromgeojson``, ``st_point`` with SRID
4326, ``st_contains``, ``st_geogfromgeojson``, ``st_area``) were
verified on this serverless runtime before this module was written.
The runtime spatial parser throws on malformed GeoJSON (there is no
try_ variant), so a null-safe structural precondition - a JSON object
carrying ``type`` and ``coordinates`` via ``get_json_object``, which
returns null on malformed JSON - gates every parse: a row whose
geometry fails the precondition is rejected as INVALID_GEOMETRY,
never a crashed run.

Both input slices are selected by landed identity exactly like F09
(the unified ingestion manifest's latest successful Bronze run for
the city/dataset, or an explicit ``source_file_id``), the two inputs
must come from the same snapshot, and all three outputs are written
with the same atomic ``replaceWhere`` city/snapshot boundary Bronze
and Silver use. Rerunning the same slice replaces all three with
identical data - the outputs are deterministic.

The pyspark imports stay inside the functions so CI can import this
module for the pure helpers without pyspark - the listings pattern.
"""

from typing import Any

from src.airbnb.ingestion import write_snapshot
from src.airbnb.listings_silver import resolve_silver_slice_identity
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

CONTRACT_PATH = "contracts/airbnb/silver_neighbourhoods.yml"
CONTRACT_KEY = "silver_neighbourhoods"

# Controlled ingestion tags for the two inputs (verified in
# config/project.yml and the ingestion manifest).
LIST_DATASET = "neighbourhoods"
GEOMETRY_DATASET = "neighbourhood_geometry"

LIST_TABLE_KEY = "neighbourhoods_bronze"
GEOMETRY_TABLE_KEY = "neighbourhood_geometry_bronze"
SILVER_TABLE_KEY = "neighbourhoods_silver"
REJECTED_TABLE_KEY = "neighbourhoods_silver_rejected"
LOCATION_CHECK_TABLE_KEY = "listing_location_check"
VALIDATED_LISTINGS_TABLE_KEY = "listings_silver_validated"

# The composite grain key shared with the contract's primary_key.
COMPOSITE_KEY = ("city_id", "snapshot_date", "neighbourhood")

LIST_SIDE = "neighbourhoods_csv"
GEOMETRY_SIDE = "neighbourhood_geometry"

REJECT_COLUMN = "reject_reasons"

# The reason codes this module implements, in contract order. The
# contract must declare exactly these - drift fails loudly at load.
IMPLEMENTED_REASON_CODES = (
    "MISSING_NAME",
    "DUPLICATE_NAME",
    "NAME_NOT_IN_GEOMETRY",
    "GEOMETRY_NOT_IN_LIST",
    "INVALID_GEOMETRY",
)

# The location-check status vocabulary, in precedence order.
IMPLEMENTED_LOCATION_STATUSES = (
    "NO_COORDINATES",
    "UNKNOWN_NEIGHBOURHOOD",
    "INSIDE",
    "OUTSIDE_STATED",
)

# Column-derivation vocabulary the contract may use (mirrored by the
# CI validator in src/quality/config_validation.py). 'from' names the
# stage a column comes from; 'source' (when present) names the
# upstream column when the value is a direct rename of it.
FROM_SIDES = (LIST_SIDE, GEOMETRY_SIDE)
# Stages that relay an upstream column - naming it is documentation:
# classification relays the row's own side's Bronze column for
# rejects, validated_listings relays the F09.2 validated column for
# the location check.
DERIVATIONS_WITH_SOURCE = ("classification", "validated_listings")
# Stages that compute a value - no upstream column exists to name.
DERIVATIONS_PURE = ("composite_key", "geodesic_area", "reference_point_in_polygon")
FROM_DERIVATIONS = (*DERIVATIONS_WITH_SOURCE, *DERIVATIONS_PURE)

# The exact Bronze column sets the two inputs must carry (verified
# against the Bronze contracts and the landed tables).
LIST_BRONZE_COLUMNS = (
    "neighbourhood_group",
    "neighbourhood",
    "_quality_reason",
    "_quality_status",
    "_source",
    "_city",
    "_snapshot_date",
    "_raw_path",
    "_run_id",
    "_ingested_at_utc",
    "_source_file_id",
    "_file_hash_sha256",
)
GEOMETRY_BRONZE_COLUMNS = (*LIST_BRONZE_COLUMNS, "geometry_json")


def _is_nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _column_entries(rules: dict[str, Any], section: str) -> list[dict[str, Any]]:
    """Return a contract column section, structurally checked (pure).

    Every entry needs a unique non-empty name, a supported type, a
    boolean nullable and a 'from' derivation from the controlled
    vocabulary. A 'source' column mapping (the upstream column name)
    is required when 'from' names an input side, optional when the
    stage relays an upstream column (classification,
    validated_listings), and forbidden when the stage computes the
    value (composite_key, geodesic_area, reference_point_in_polygon).
    """
    entries = rules.get(section)
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"contract '{section}' must be a non-empty list")

    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise TypeError(f"'{section}' entry must be a mapping: {entry!r}")
        name = entry.get("name")
        if not _is_nonempty_string(name):
            raise ValueError(f"'{section}' entry needs a non-empty 'name'")
        if name in seen:
            raise ValueError(f"'{section}' column {name!r} is declared twice")
        seen.add(name)

        derived_from = entry.get("from")
        has_source = _is_nonempty_string(entry.get("source"))
        if derived_from in FROM_SIDES:
            if not has_source:
                raise ValueError(
                    f"'{section}' column {name!r} derives from "
                    f"{derived_from!r} and needs a 'source' column name"
                )
        elif derived_from in DERIVATIONS_WITH_SOURCE:
            pass
        elif derived_from in DERIVATIONS_PURE:
            if has_source:
                raise ValueError(
                    f"'{section}' column {name!r} is computed "
                    f"({derived_from!r}) and must not name a 'source'"
                )
        else:
            raise ValueError(
                f"'{section}' column {name!r}: unknown 'from' value "
                f"{derived_from!r}; expected one of "
                f"{sorted((*FROM_SIDES, *FROM_DERIVATIONS))}"
            )

        if not isinstance(entry.get("nullable"), bool):
            raise TypeError(f"'{section}' column {name!r}: 'nullable' must be boolean")
        if not _is_nonempty_string(entry.get("type")):
            raise ValueError(f"'{section}' column {name!r}: 'type' must be a string")
    return entries


def reason_codes(rules: dict[str, Any]) -> tuple[str, ...]:
    """The contract's reason codes, in contract order, cross-checked."""
    entries = rules.get("reason_codes")
    if not isinstance(entries, list) or not entries:
        raise ValueError("contract 'reason_codes' must be a non-empty list")
    codes: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict) or not _is_nonempty_string(entry.get("code")):
            raise ValueError(f"reason-code entry needs a non-empty 'code': {entry!r}")
        if entry.get("severity") != "reject":
            raise ValueError(
                f"reason code {entry.get('code')!r}: this product has no "
                "warning severities; severity must be 'reject'"
            )
        if not _is_nonempty_string(entry.get("rationale")):
            raise ValueError(
                f"reason code {entry.get('code')!r} needs a non-empty 'rationale'"
            )
        codes.append(entry["code"])
    if tuple(codes) != IMPLEMENTED_REASON_CODES:
        raise ValueError(
            "contract reason codes do not match the implemented codes "
            f"{list(IMPLEMENTED_REASON_CODES)}: got {codes}. The contract "
            "and the classifier must stay in lockstep."
        )
    return tuple(codes)


def location_statuses(rules: dict[str, Any]) -> tuple[str, ...]:
    """The contract's location-check statuses, cross-checked (sorted set)."""
    location = rules.get("location_check")
    if not isinstance(location, dict) or not location:
        raise ValueError("contract 'location_check' must be a non-empty mapping")
    if location.get("warning_only") is not True:
        raise ValueError(
            "location_check.warning_only must be true: the location check "
            "is a warning product and must never modify the F09 tables"
        )
    statuses = location.get("statuses")
    if (
        not isinstance(statuses, list)
        or not statuses
        or any(not _is_nonempty_string(status) for status in statuses)
    ):
        raise ValueError(
            "location_check.statuses must be a non-empty list of non-blank strings"
        )
    if sorted(statuses) != sorted(IMPLEMENTED_LOCATION_STATUSES):
        raise ValueError(
            "location_check.statuses do not match the implemented "
            f"vocabulary {sorted(IMPLEMENTED_LOCATION_STATUSES)}: got "
            f"{sorted(statuses)}"
        )
    return tuple(statuses)


def accepted_column_names(rules: dict[str, Any]) -> tuple[str, ...]:
    """The accepted product's column names, in contract order."""
    return tuple(entry["name"] for entry in _column_entries(rules, "columns"))


def rejected_column_names(rules: dict[str, Any]) -> tuple[str, ...]:
    """The rejected product's column names, in contract order."""
    return tuple(entry["name"] for entry in _column_entries(rules, "rejected_columns"))


def location_column_names(rules: dict[str, Any]) -> tuple[str, ...]:
    """The location-check product's column names, in contract order."""
    location = rules.get("location_check")
    if not isinstance(location, dict):
        raise TypeError("contract 'location_check' must be a mapping")
    entries = _column_entries(location, "columns")
    return tuple(entry["name"] for entry in entries)


def load_neighbourhoods_rules(repo_root_dir: Any = None) -> dict[str, Any]:
    """Load the F10.2 contract and run every structural check (pure)."""
    contract = load_contract((repo_root_dir or repo_root()) / CONTRACT_PATH)
    rules = get_table_rules(contract, CONTRACT_KEY)

    version = rules.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise ValueError("contract 'version' must be a positive integer")

    for key in ("table", "rejected_table", "location_check_table", "grain"):
        if not _is_nonempty_string(rules.get(key)):
            raise ValueError(f"contract {key!r} must be a non-empty string")

    primary_key = rules.get("primary_key")
    if (
        not isinstance(primary_key, list)
        or not primary_key
        or any(not _is_nonempty_string(name) for name in primary_key)
    ):
        raise ValueError("contract 'primary_key' must be a non-empty list")
    if tuple(primary_key) != COMPOSITE_KEY:
        raise ValueError(
            "contract primary_key must be the grain key "
            f"{list(COMPOSITE_KEY)}, got {primary_key!r}"
        )

    inputs = rules.get("inputs")
    if not isinstance(inputs, dict) or sorted(inputs) != sorted(FROM_SIDES):
        raise ValueError(
            f"contract 'inputs' must map {sorted(FROM_SIDES)} to their Bronze contracts"
        )

    accepted = accepted_column_names(rules)
    if list(COMPOSITE_KEY) != [name for name in accepted if name in COMPOSITE_KEY]:
        # Guard: the grain columns must all be declared.
        missing = [name for name in COMPOSITE_KEY if name not in accepted]
        if missing:
            raise ValueError(f"grain columns missing from the contract: {missing}")

    reason_codes(rules)
    location_statuses(rules)
    rejected_column_names(rules)
    location_column_names(rules)
    return rules


def neighbourhood_key_value(city_id: str, neighbourhood: str) -> str:
    """Pure mirror of the composite_key derivation (CI-safe).

    The Spark expression is concat_ws('|', city_id, lower(trim(name)));
    this mirror lets tests assert key stability without Spark. City
    registry ids are clean slugs, so the mirror's strip() is a no-op
    on real slices.
    """
    if not isinstance(city_id, str) or not city_id.strip():
        raise ValueError("city_id is required to derive the neighbourhood key")
    if not isinstance(neighbourhood, str) or not neighbourhood.strip():
        raise ValueError("a neighbourhood name is required to derive the key")
    return f"{city_id.strip()}|{neighbourhood.strip().lower()}"


def expected_list_bronze_columns() -> tuple[str, ...]:
    """The exact Bronze columns the list input must carry."""
    return LIST_BRONZE_COLUMNS


def expected_geometry_bronze_columns() -> tuple[str, ...]:
    """The exact Bronze columns the geometry input must carry."""
    return GEOMETRY_BRONZE_COLUMNS


def _check_bronze_columns(frame, expected: tuple[str, ...], label: str) -> None:
    expected_set = set(expected)
    actual_set = set(frame.columns)
    if actual_set != expected_set:
        missing = sorted(expected_set - actual_set)
        extra = sorted(actual_set - expected_set)
        raise ValueError(
            f"The {label} Bronze slice does not match the documented "
            f"schema; missing: {missing}; unexpected: {extra}. Update the "
            "Silver contract accounting deliberately, never silently."
        )


def _normalize_list(list_bronze_df):
    """Project the list input to the working shape (names trimmed)."""
    from pyspark.sql import functions as F

    _check_bronze_columns(list_bronze_df, LIST_BRONZE_COLUMNS, "neighbourhoods list")
    return list_bronze_df.select(
        F.col("_city").alias("city_id"),
        F.col("_snapshot_date").alias("snapshot_date"),
        F.trim(F.col("neighbourhood")).alias("neighbourhood"),
        F.when(F.trim(F.col("neighbourhood_group")) == "", F.lit(None))
        .otherwise(F.trim(F.col("neighbourhood_group")))
        .alias("neighbourhood_group"),
        F.col("_source").alias("source_name"),
        F.col("_run_id").alias("run_id"),
        F.col("_raw_path").alias("raw_path"),
        F.col("_source_file_id").alias("file_id"),
        F.col("_file_hash_sha256").alias("file_hash"),
        F.col("_ingested_at_utc").alias("ingested_at"),
        F.col("_quality_status").alias("quality_status"),
        F.col("_quality_reason").alias("quality_reason"),
    )


def _normalize_geometry(geometry_bronze_df):
    """Project the geometry input to the working shape.

    The geometry side's neighbourhood_group is dropped: the official
    list file is the authoritative source of names and groups (the
    F07.2 two-asset decision); Silver joins the two deliberately.
    """
    from pyspark.sql import functions as F

    _check_bronze_columns(
        geometry_bronze_df, GEOMETRY_BRONZE_COLUMNS, "neighbourhood geometry"
    )
    return geometry_bronze_df.select(
        F.col("_city").alias("city_id"),
        F.col("_snapshot_date").alias("snapshot_date"),
        F.trim(F.col("neighbourhood")).alias("neighbourhood"),
        F.col("geometry_json").alias("geometry_geojson"),
        F.col("_source").alias("source_name"),
        F.col("_run_id").alias("run_id"),
        F.col("_raw_path").alias("raw_path"),
        F.col("_source_file_id").alias("file_id"),
        F.col("_file_hash_sha256").alias("file_hash"),
        F.col("_ingested_at_utc").alias("ingested_at"),
        F.col("_quality_status").alias("quality_status"),
        F.col("_quality_reason").alias("quality_reason"),
    )


def _name_present():
    """A row carries a keyable name: non-null and not blank."""
    from pyspark.sql import functions as F

    return F.col("neighbourhood").isNotNull() & (F.col("neighbourhood") != "")


def _geometry_structurally_ok():
    """A null-safe GeoJSON geometry precondition.

    st_geomfromgeojson throws on malformed input (verified live; no
    try_ variant exists), so the spatial parse is gated on this
    structural check: a JSON object carrying 'type' and 'coordinates'.
    get_json_object returns null for malformed JSON and for missing
    keys (verified live), never throws.
    """
    from pyspark.sql import functions as F

    geometry = F.col("geometry_geojson")
    return (
        geometry.isNotNull()
        & (F.trim(geometry) != "")
        & F.get_json_object(geometry, "$.type").isNotNull()
        & F.get_json_object(geometry, "$.coordinates").isNotNull()
    )


def _reason_array(codes: tuple[tuple[str, Any], ...]):
    """A filtered array of reason-code literals, given (code, condition)s."""
    from pyspark.sql import functions as F

    entries = [F.when(condition, F.lit(code)) for code, condition in codes]
    return F.filter(F.array(*entries), lambda code: code.isNotNull())


def classify_neighbourhoods(list_bronze_df, geometry_bronze_df):
    """Split the two inputs into accepted pairs and rejected rows.

    Returns ``(accepted_df, rejected_df)`` in the contract shapes:
    the accepted frame has one row per pairable neighbourhood with
    both sides' lineage and the geodesic area; the rejected frame has
    one row per unpaired input row with its side, reason codes and its
    own side's lineage. The classification is complete (per side:
    every input row is either in an accepted pair or rejected) and
    deterministic.
    """
    from pyspark.sql import functions as F

    list_norm = _normalize_list(list_bronze_df)
    geometry_norm = _normalize_geometry(geometry_bronze_df)

    # Per-name counts on each side, over name-present rows only.
    list_counts = (
        list_norm.where(_name_present())
        .groupBy(*COMPOSITE_KEY)
        .agg(F.count(F.lit(1)).alias("_list_rows_per_name"))
    )
    geometry_counts = (
        geometry_norm.where(_name_present())
        .groupBy(*COMPOSITE_KEY)
        .agg(
            F.count(F.lit(1)).alias("_geometry_rows_per_name"),
            F.sum(_geometry_structurally_ok().cast("int")).alias(
                "_geometry_parseable_per_name"
            ),
        )
    )

    list_annotated = (
        list_norm.join(list_counts, list(COMPOSITE_KEY), "left")
        .join(geometry_counts, list(COMPOSITE_KEY), "left")
        .withColumn("_name_ok", _name_present())
        .withColumn(
            "_list_unique",
            F.col("_name_ok")
            & (F.coalesce(F.col("_list_rows_per_name"), F.lit(0)) == 1),
        )
    )
    geometry_annotated = (
        geometry_norm.join(geometry_counts, list(COMPOSITE_KEY), "left")
        .join(list_counts, list(COMPOSITE_KEY), "left")
        .withColumn("_name_ok", _name_present())
        .withColumn("_geometry_ok", _geometry_structurally_ok())
        .withColumn(
            "_geometry_unique",
            F.col("_name_ok")
            & (F.coalesce(F.col("_geometry_rows_per_name"), F.lit(0)) == 1),
        )
        .withColumn(
            "_geometry_eligible", F.col("_geometry_unique") & F.col("_geometry_ok")
        )
    )

    # --- accepted pairs: unique clean names on both sides -------------
    eligible_list = list_annotated.where(F.col("_list_unique")).select(
        *COMPOSITE_KEY,
        "neighbourhood_group",
        "source_name",
        F.col("run_id").alias("l_run_id"),
        F.col("raw_path").alias("l_raw_path"),
        F.col("file_id").alias("l_file_id"),
        F.col("file_hash").alias("l_file_hash"),
        F.col("ingested_at").alias("l_ingested_at"),
        F.col("quality_status").alias("l_quality_status"),
        F.col("quality_reason").alias("l_quality_reason"),
    )
    eligible_geometry = geometry_annotated.where(F.col("_geometry_eligible")).select(
        *COMPOSITE_KEY,
        "geometry_geojson",
        F.col("run_id").alias("g_run_id"),
        F.col("raw_path").alias("g_raw_path"),
        F.col("file_id").alias("g_file_id"),
        F.col("file_hash").alias("g_file_hash"),
        F.col("ingested_at").alias("g_ingested_at"),
        F.col("quality_status").alias("g_quality_status"),
        F.col("quality_reason").alias("g_quality_reason"),
    )

    paired = eligible_list.join(eligible_geometry, list(COMPOSITE_KEY), "inner")
    accepted_df = paired.select(
        *COMPOSITE_KEY,
        F.concat_ws("|", F.col("city_id"), F.lower(F.col("neighbourhood"))).alias(
            "neighbourhood_key"
        ),
        "neighbourhood_group",
        "geometry_geojson",
        (F.expr("st_area(st_geogfromgeojson(geometry_geojson))") / F.lit(1e6)).alias(
            "area_sq_km"
        ),
        "source_name",
        F.col("l_run_id").alias("neighbourhoods_source_run_id"),
        F.col("l_raw_path").alias("neighbourhoods_source_raw_path"),
        F.col("l_file_id").alias("neighbourhoods_source_file_id"),
        F.col("l_file_hash").alias("neighbourhoods_source_file_hash_sha256"),
        F.col("l_ingested_at").alias("neighbourhoods_source_ingested_at_utc"),
        F.col("g_run_id").alias("geometry_source_run_id"),
        F.col("g_raw_path").alias("geometry_source_raw_path"),
        F.col("g_file_id").alias("geometry_source_file_id"),
        F.col("g_file_hash").alias("geometry_source_file_hash_sha256"),
        F.col("g_ingested_at").alias("geometry_source_ingested_at_utc"),
        F.col("l_quality_status").alias("neighbourhoods_bronze_quality_status"),
        F.col("l_quality_reason").alias("neighbourhoods_bronze_quality_reason"),
        F.col("g_quality_status").alias("geometry_bronze_quality_status"),
        F.col("g_quality_reason").alias("geometry_bronze_quality_reason"),
    )

    pair_keys = paired.select(*COMPOSITE_KEY)

    # --- rejected rows: everything not in an accepted pair -------------
    # Pairing codes are only evaluated for rows whose own side is
    # clean (name present, unique on that side): a row already
    # rejected for its own missing/duplicated name never also claims a
    # pairing failure. The geometry side's failure propagates to its
    # unpaired list partner.
    rejected_list_base = list_annotated.join(
        pair_keys, list(COMPOSITE_KEY), "left_anti"
    )
    rejected_list_base = (
        rejected_list_base.withColumn(
            "_pairing_clean_unique",
            F.col("_list_unique")
            & (F.coalesce(F.col("_geometry_rows_per_name"), F.lit(0)) == 0),
        )
        .withColumn(
            "_pairing_ambiguous",
            F.col("_list_unique")
            & (F.coalesce(F.col("_geometry_rows_per_name"), F.lit(0)) > 1),
        )
        .withColumn(
            "_pairing_invalid_geometry",
            F.col("_list_unique")
            & (F.coalesce(F.col("_geometry_rows_per_name"), F.lit(0)) == 1)
            & (F.coalesce(F.col("_geometry_parseable_per_name"), F.lit(0)) == 0),
        )
    )
    rejected_list = rejected_list_base.select(
        F.col("city_id"),
        F.col("snapshot_date"),
        F.expr("nullif(neighbourhood, '')").alias("neighbourhood"),
        F.lit(LIST_SIDE).alias("source_side"),
        _reason_array(
            (
                ("MISSING_NAME", ~F.col("_name_ok")),
                (
                    "DUPLICATE_NAME",
                    (F.col("_name_ok") & (F.col("_list_rows_per_name") > 1))
                    | F.col("_pairing_ambiguous"),
                ),
                ("NAME_NOT_IN_GEOMETRY", F.col("_pairing_clean_unique")),
                ("INVALID_GEOMETRY", F.col("_pairing_invalid_geometry")),
            )
        ).alias(REJECT_COLUMN),
        "source_name",
        F.col("run_id").alias("source_run_id"),
        F.col("raw_path").alias("source_raw_path"),
        F.col("file_id").alias("source_file_id"),
        F.col("file_hash").alias("source_file_hash_sha256"),
        F.col("ingested_at").alias("source_ingested_at_utc"),
        F.col("quality_status").alias("bronze_quality_status"),
        F.col("quality_reason").alias("bronze_quality_reason"),
    )

    rejected_geometry_base = geometry_annotated.join(
        pair_keys, list(COMPOSITE_KEY), "left_anti"
    )
    rejected_geometry_base = rejected_geometry_base.withColumn(
        "_pairing_not_in_list",
        F.col("_geometry_eligible")
        & (F.coalesce(F.col("_list_rows_per_name"), F.lit(0)) == 0),
    ).withColumn(
        "_pairing_ambiguous",
        F.col("_geometry_eligible")
        & (F.coalesce(F.col("_list_rows_per_name"), F.lit(0)) > 1),
    )
    rejected_geometry = rejected_geometry_base.select(
        F.col("city_id"),
        F.col("snapshot_date"),
        F.expr("nullif(neighbourhood, '')").alias("neighbourhood"),
        F.lit(GEOMETRY_SIDE).alias("source_side"),
        _reason_array(
            (
                ("MISSING_NAME", ~F.col("_name_ok")),
                (
                    "DUPLICATE_NAME",
                    (
                        F.col("_name_ok")
                        & (F.coalesce(F.col("_geometry_rows_per_name"), F.lit(0)) > 1)
                    )
                    | F.col("_pairing_ambiguous"),
                ),
                ("GEOMETRY_NOT_IN_LIST", F.col("_pairing_not_in_list")),
                ("INVALID_GEOMETRY", F.col("_name_ok") & ~F.col("_geometry_ok")),
            )
        ).alias(REJECT_COLUMN),
        "source_name",
        F.col("run_id").alias("source_run_id"),
        F.col("raw_path").alias("source_raw_path"),
        F.col("file_id").alias("source_file_id"),
        F.col("file_hash").alias("source_file_hash_sha256"),
        F.col("ingested_at").alias("source_ingested_at_utc"),
        F.col("quality_status").alias("bronze_quality_status"),
        F.col("quality_reason").alias("bronze_quality_reason"),
    )

    rejected_df = rejected_list.unionByName(rejected_geometry)
    return accepted_df, rejected_df


def build_location_check(validated_listings_df, accepted_reference_df):
    """Build the read-only listing location check product.

    One output row per validated listing: whether its point falls
    inside the boundary of its stated ``neighbourhood_cleansed``, and
    which neighbourhood actually contains it (point-in-polygon across
    the whole accepted reference; if a point falls inside overlapping
    boundaries the alphabetically first containing neighbourhood is
    recorded - deterministic). Status precedence: NO_COORDINATES,
    then UNKNOWN_NEIGHBOURHOOD, then INSIDE vs OUTSIDE_STATED.
    Reads both inputs only; never modifies or filters them.
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    listings = validated_listings_df.select(
        F.col("city_id"),
        F.col("snapshot_date"),
        F.col("listing_id"),
        F.col("latitude"),
        F.col("longitude"),
        F.expr("nullif(trim(neighbourhood_cleansed), '')").alias(
            "stated_neighbourhood"
        ),
        F.col("source_file_id").alias("listing_source_file_id"),
        F.col("source_run_id").alias("listing_source_run_id"),
    )
    reference = accepted_reference_df.select(
        F.col("city_id"),
        F.col("snapshot_date"),
        F.col("neighbourhood"),
        F.col("neighbourhood_key"),
        F.expr("st_geomfromgeojson(geometry_geojson)").alias("boundary"),
    )

    # Which neighbourhood actually contains each listing point.
    containing = (
        listings.alias("l")
        .where(F.col("l.latitude").isNotNull() & F.col("l.longitude").isNotNull())
        .join(
            reference.alias("r"),
            (F.col("l.city_id") == F.col("r.city_id"))
            & (F.col("l.snapshot_date") == F.col("r.snapshot_date"))
            & F.expr(
                "st_contains(r.boundary, st_point(l.longitude, l.latitude, 4326))"
            ),
            "inner",
        )
        .select(
            F.col("l.city_id").alias("city_id"),
            F.col("l.snapshot_date").alias("snapshot_date"),
            F.col("l.listing_id").alias("listing_id"),
            F.col("r.neighbourhood").alias("containing_neighbourhood"),
            F.col("r.neighbourhood_key").alias("containing_neighbourhood_key"),
        )
    )
    containing_rank = Window.partitionBy(
        "city_id", "snapshot_date", "listing_id"
    ).orderBy(F.col("containing_neighbourhood").asc())
    containing = (
        containing.withColumn("_rank", F.row_number().over(containing_rank))
        .where(F.col("_rank") == 1)
        .drop("_rank")
    )

    # The stated boundary (null when the stated name is unknown).
    stated = (
        listings.alias("l")
        .join(
            reference.alias("r"),
            (F.col("l.city_id") == F.col("r.city_id"))
            & (F.col("l.snapshot_date") == F.col("r.snapshot_date"))
            & (F.col("l.stated_neighbourhood") == F.col("r.neighbourhood")),
            "left",
        )
        .select(
            F.col("l.city_id").alias("city_id"),
            F.col("l.snapshot_date").alias("snapshot_date"),
            F.col("l.listing_id").alias("listing_id"),
            F.col("l.latitude").alias("latitude"),
            F.col("l.longitude").alias("longitude"),
            F.col("l.stated_neighbourhood").alias("stated_neighbourhood"),
            F.col("r.boundary").alias("stated_boundary"),
            F.col("l.listing_source_file_id").alias("listing_source_file_id"),
            F.col("l.listing_source_run_id").alias("listing_source_run_id"),
        )
    )

    return stated.join(
        containing, ["city_id", "snapshot_date", "listing_id"], "left"
    ).select(
        "city_id",
        "snapshot_date",
        "listing_id",
        "latitude",
        "longitude",
        "stated_neighbourhood",
        F.when(
            F.col("latitude").isNull() | F.col("longitude").isNull(),
            F.lit("NO_COORDINATES"),
        )
        .when(
            F.col("stated_neighbourhood").isNull() | F.col("stated_boundary").isNull(),
            F.lit("UNKNOWN_NEIGHBOURHOOD"),
        )
        .when(
            F.expr("st_contains(stated_boundary, st_point(longitude, latitude, 4326))"),
            F.lit("INSIDE"),
        )
        .otherwise(F.lit("OUTSIDE_STATED"))
        .alias("status"),
        "containing_neighbourhood",
        "containing_neighbourhood_key",
        "listing_source_file_id",
        "listing_source_run_id",
    )


def run_neighbourhoods_silver(
    spark,
    run_mode: str = "test",
    city_id: str = "toronto",
    list_source_file_id: str | None = None,
    geometry_source_file_id: str | None = None,
) -> dict[str, Any]:
    """Run the complete F10.2 flow over one city/snapshot slice.

    Resolves every destination through the environment resolver (test
    mode can only touch ``trippilot_test``), selects both Bronze
    slices by landed identity, classifies them under the contract,
    asserts the per-side no-silent-loss and unique-key guarantees,
    atomically replaces the accepted, rejected and location-check
    slices, and returns the evidence summary. Rerunning the same
    slices replaces all three products with identical data.
    """
    from pyspark.sql import functions as F

    run_mode = validate_run_mode(run_mode)
    list_table = resolve_table(LIST_TABLE_KEY, run_mode)
    geometry_table = resolve_table(GEOMETRY_TABLE_KEY, run_mode)
    silver_table = validate_destination(
        resolve_table(SILVER_TABLE_KEY, run_mode), run_mode
    )
    rejected_table = validate_destination(
        resolve_table(REJECTED_TABLE_KEY, run_mode), run_mode
    )
    location_table = validate_destination(
        resolve_table(LOCATION_CHECK_TABLE_KEY, run_mode), run_mode
    )
    validated_listings_table = resolve_table(VALIDATED_LISTINGS_TABLE_KEY, run_mode)
    ingestion_manifest_table = resolve_table("ingestion_manifest", run_mode)

    root = repo_root()
    # Load and structurally validate the contract before anything else:
    # contract drift fails loudly here, never mid-write.
    load_neighbourhoods_rules(root)

    registry = load_city_registry(root)
    project_config = load_project_config(root)
    city = get_city(registry, city_id)
    if city is None or city.get("enabled") is not True:
        raise ValueError(
            f"city {city_id!r} is not registered and enabled in the city registry"
        )

    ingestion_store = IngestionManifestStore(ingestion_manifest_table, spark=spark)
    list_identity = resolve_silver_slice_identity(
        project_config,
        registry,
        ingestion_store.list_for_city_dataset(city_id, LIST_DATASET),
        city_id,
        LIST_DATASET,
        list_source_file_id,
    )
    geometry_identity = resolve_silver_slice_identity(
        project_config,
        registry,
        ingestion_store.list_for_city_dataset(city_id, GEOMETRY_DATASET),
        city_id,
        GEOMETRY_DATASET,
        geometry_source_file_id,
    )
    if list_identity["snapshot_date"] != geometry_identity["snapshot_date"]:
        raise ValueError(
            "The neighbourhood list and the boundary geometry must come "
            "from the same snapshot (selected "
            f"{list_identity['snapshot_date']} and "
            f"{geometry_identity['snapshot_date']}); refusing to pair "
            "different snapshots."
        )
    snapshot_date = list_identity["snapshot_date"]

    print(f"List source:      {list_table}")
    print(f"Geometry source:  {geometry_table}")
    print(
        f"Selected slices:  {city_id} / {snapshot_date} / "
        f"{list_identity['source_file_id']} (list) | "
        f"{geometry_identity['source_file_id']} (geometry)"
    )
    print(f"Reference target: {silver_table}")
    print(f"Rejected target:  {rejected_table}")
    print(f"Location target: {location_table}")

    list_df = (
        spark.table(list_table)
        .where(F.col("_city") == city_id)
        .where(F.col("_snapshot_date") == snapshot_date)
        .where(F.col("_source_file_id") == list_identity["source_file_id"])
    )
    geometry_df = (
        spark.table(geometry_table)
        .where(F.col("_city") == city_id)
        .where(F.col("_snapshot_date") == snapshot_date)
        .where(F.col("_source_file_id") == geometry_identity["source_file_id"])
    )

    list_rows = list_df.count()
    geometry_rows = geometry_df.count()
    if list_rows == 0 or geometry_rows == 0:
        raise ValueError(
            "A selected Bronze slice contains no rows; the ingestion "
            "manifest and the Bronze tables disagree - run the Bronze "
            "flow for both neighbourhood assets first."
        )

    accepted_df, rejected_df = classify_neighbourhoods(list_df, geometry_df)

    accepted_rows = accepted_df.count()
    rejected_rows = rejected_df.count()
    rejected_list_rows = rejected_df.where(F.col("source_side") == LIST_SIDE).count()
    rejected_geometry_rows = rejected_df.where(
        F.col("source_side") == GEOMETRY_SIDE
    ).count()
    if accepted_rows + rejected_list_rows != list_rows:
        raise AssertionError(
            f"Every list row must be in an accepted pair or rejected "
            f"({list_rows} in, {accepted_rows} accepted + "
            f"{rejected_list_rows} rejected) - no silent loss."
        )
    if accepted_rows + rejected_geometry_rows != geometry_rows:
        raise AssertionError(
            f"Every geometry row must be in an accepted pair or rejected "
            f"({geometry_rows} in, {accepted_rows} accepted + "
            f"{rejected_geometry_rows} rejected) - no silent loss."
        )
    distinct_keys = accepted_df.select(*COMPOSITE_KEY).distinct().count()
    if distinct_keys != accepted_rows:
        raise AssertionError(
            "Accepted rows must carry unique composite keys "
            f"({accepted_rows} rows, {distinct_keys} distinct keys); "
            "the pairing policy failed - refusing to write."
        )

    write_snapshot(
        accepted_df,
        silver_table,
        city_id,
        snapshot_date,
        "city_id",
        "snapshot_date",
    )
    write_snapshot(
        rejected_df,
        rejected_table,
        city_id,
        snapshot_date,
        "city_id",
        "snapshot_date",
    )
    print(
        f"Wrote {accepted_rows} reference rows to {silver_table} and "
        f"{rejected_rows} rejected rows to {rejected_table} "
        "(slices replaced atomically)."
    )

    # --- read-only location check over the validated F09.2 slice ------
    listings_df = (
        spark.table(validated_listings_table)
        .where(F.col("city_id") == city_id)
        .where(F.col("snapshot_date") == snapshot_date)
    )
    listings_rows = listings_df.count()
    if listings_rows == 0:
        raise ValueError(
            "The validated listings slice for this city/snapshot is "
            "empty; run the F09 flow first - the location check covers "
            "every validated listing."
        )

    location_df = build_location_check(listings_df, accepted_df)
    location_rows = location_df.count()
    if location_rows != listings_rows:
        raise AssertionError(
            "The location check must cover every validated listing "
            f"exactly once ({listings_rows} listings, "
            f"{location_rows} output rows) - no silent loss."
        )
    distinct_listings = (
        location_df.select("city_id", "snapshot_date", "listing_id").distinct().count()
    )
    if distinct_listings != location_rows:
        raise AssertionError(
            "The location check output must carry one row per listing "
            f"({location_rows} rows, {distinct_listings} distinct "
            "listings) - refusing to write."
        )
    invalid_statuses = location_df.where(
        ~F.col("status").isin(list(IMPLEMENTED_LOCATION_STATUSES))
    ).count()
    if invalid_statuses:
        raise AssertionError(
            f"{invalid_statuses} location-check rows carry a status "
            "outside the contract vocabulary - refusing to write."
        )

    write_snapshot(
        location_df,
        location_table,
        city_id,
        snapshot_date,
        "city_id",
        "snapshot_date",
    )
    print(
        f"Wrote {location_rows} location-check rows to {location_table} "
        "(slice replaced atomically; the F09 tables were only read)."
    )

    reason_counts: dict[str, int] = {}
    if rejected_rows:
        reason_rows = (
            rejected_df.select(F.explode(F.col(REJECT_COLUMN)).alias("code"))
            .groupBy("code")
            .count()
            .collect()
        )
        reason_counts = {row["code"]: row["count"] for row in reason_rows}
    status_rows = location_df.groupBy("status").count().collect()
    status_counts = {row["status"]: row["count"] for row in status_rows}

    print(
        f"Classified {list_rows} list rows + {geometry_rows} geometry "
        f"rows: {accepted_rows} accepted, {rejected_rows} rejected "
        f"({rejected_list_rows} list side, {rejected_geometry_rows} "
        "geometry side)."
    )
    if reason_counts:
        print(f"Reject codes: {reason_counts}")
    print(f"Location-check statuses: {status_counts}")

    return {
        "run_mode": run_mode,
        "list_table": list_table,
        "geometry_table": geometry_table,
        "silver_table": silver_table,
        "rejected_table": rejected_table,
        "location_table": location_table,
        "validated_listings_table": validated_listings_table,
        "city_id": city_id,
        "snapshot_date": snapshot_date,
        "list_source_file_id": list_identity["source_file_id"],
        "geometry_source_file_id": geometry_identity["source_file_id"],
        "list_rows": list_rows,
        "geometry_rows": geometry_rows,
        "accepted_rows": accepted_rows,
        "rejected_rows": rejected_rows,
        "rejected_list_rows": rejected_list_rows,
        "rejected_geometry_rows": rejected_geometry_rows,
        "reason_counts": reason_counts,
        "listings_rows": listings_rows,
        "location_rows": location_rows,
        "status_counts": status_counts,
        "accepted_df": accepted_df,
        "rejected_df": rejected_df,
        "location_df": location_df,
    }
