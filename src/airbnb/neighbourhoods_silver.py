"""Neighbourhood reference & geometry Silver product (F10.2).

Combines the two Bronze representations of the official neighbourhood
snapshot - the list (``neighbourhoods.csv`` -> Bronze
``airbnb_neighbourhoods_bronze``) and the boundary shapes
(``neighbourhoods.geojson`` -> Bronze
``airbnb_neighbourhood_geometry_bronze``) - into ONE validated Silver
reference driven by the versioned contract
``contracts/airbnb/silver_neighbourhoods.yml``:

* The accepted product carries one row per (city_id, snapshot_date,
  neighbourhood_group, neighbourhood): the trimmed official name, a stable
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

Features that share one group and name are one area published in pieces, so they are
joined before pairing (``merge_split_shapes``).

Pairing policy (deterministic, no arbitrary winners): only rows that
pass name presence and per-side uniqueness can pair, on the trimmed
(group, name) within the same city/snapshot slice. A duplicated pair rejects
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

Each input slice is the newest successful load in the load log; the
two inputs
must come from the same snapshot, and all three outputs are written
with the same atomic ``replaceWhere`` city/snapshot boundary Bronze
and Silver use. Rerunning the same slice replaces all three with
identical data - the outputs are deterministic.

The pyspark imports stay inside the functions so CI can import this
module for the pure helpers without pyspark - the listings pattern.
"""

import json
from typing import Any

from src.airbnb.ingestion import write_snapshot
from src.airbnb.loader import loaded_slice
from src.common.city_registry import get_city, load_city_registry
from src.common.environment import (
    repo_root,
    resolve_table,
)

# Controlled ingestion tags for the two inputs (verified in
# config/project.yml and the load log).
LIST_DATASET = "neighbourhoods"
GEOMETRY_DATASET = "neighbourhood_geometry"

LIST_TABLE_KEY = "neighbourhoods_bronze"
GEOMETRY_TABLE_KEY = "neighbourhood_geometry_bronze"
SILVER_TABLE_KEY = "neighbourhoods_silver"
REJECTED_TABLE_KEY = "neighbourhoods_silver_rejected"
LOCATION_CHECK_TABLE_KEY = "listing_location_check"
VALIDATED_LISTINGS_TABLE_KEY = "listings_silver_validated"

# The composite grain key shared with the contract's primary_key.
# A neighbourhood is (group, name): Lisbon has two "Ventosa" (ADR-017).
COMPOSITE_KEY = ("city_id", "snapshot_date", "neighbourhood_group", "neighbourhood")

LIST_SIDE = "neighbourhoods_csv"
GEOMETRY_SIDE = "neighbourhood_geometry"

REJECT_COLUMN = "reject_reasons"


# The location-check status vocabulary, in precedence order.
IMPLEMENTED_LOCATION_STATUSES = (
    "NO_COORDINATES",
    "UNKNOWN_NEIGHBOURHOOD",
    "INSIDE",
    "OUTSIDE_STATED",
)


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


def _group():
    """The trimmed group, '' when there is none, so that it can be joined on."""
    from pyspark.sql import functions as F

    return F.coalesce(F.trim(F.col("neighbourhood_group")), F.lit("")).alias(
        "neighbourhood_group"
    )


def _normalize_list(list_bronze_df):
    """Project the list input to the working shape (names trimmed)."""
    from pyspark.sql import functions as F

    _check_bronze_columns(list_bronze_df, LIST_BRONZE_COLUMNS, "neighbourhoods list")
    return list_bronze_df.select(
        F.col("_city").alias("city_id"),
        F.col("_snapshot_date").alias("snapshot_date"),
        F.trim(F.col("neighbourhood")).alias("neighbourhood"),
        _group(),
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

    The group is kept only to pair on it: a name alone is not unique.
    """
    from pyspark.sql import functions as F

    _check_bronze_columns(
        geometry_bronze_df, GEOMETRY_BRONZE_COLUMNS, "neighbourhood geometry"
    )
    return geometry_bronze_df.select(
        F.col("_city").alias("city_id"),
        F.col("_snapshot_date").alias("snapshot_date"),
        _group(),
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


def _rejected(frame, side: str, reasons):
    """One side's rejected rows in the contract shape, with its own lineage."""
    from pyspark.sql import functions as F

    return frame.select(
        "city_id",
        "snapshot_date",
        F.expr("nullif(neighbourhood, '')").alias("neighbourhood"),
        F.lit(side).alias("source_side"),
        _reason_array(reasons).alias(REJECT_COLUMN),
        "source_name",
        F.col("run_id").alias("source_run_id"),
        F.col("raw_path").alias("source_raw_path"),
        F.col("file_id").alias("source_file_id"),
        F.col("file_hash").alias("source_file_hash_sha256"),
        F.col("ingested_at").alias("source_ingested_at_utc"),
        F.col("quality_status").alias("bronze_quality_status"),
        F.col("quality_reason").alias("bronze_quality_reason"),
    )


def _as_one_area(shapes: list[str]) -> str | None:
    """One MultiPolygon from several polygon shapes, or None if one is unreadable."""
    polygons = []
    for text in shapes:
        try:
            shape = json.loads(text)
            kind, coordinates = shape["type"], shape["coordinates"]
        except (ValueError, TypeError, KeyError):
            return None
        if kind == "Polygon":
            polygons.append(coordinates)
        elif kind == "MultiPolygon":
            polygons.extend(coordinates)
        else:
            return None
    # Sorted, so a rerun gives the same text.
    polygons.sort(key=json.dumps)
    return json.dumps(
        {"type": "MultiPolygon", "coordinates": polygons}, separators=(",", ":")
    )


def merge_split_shapes(geometry_bronze_df):
    """Join the features of one group and name: one area published in pieces.

    Bronze keeps every feature as published. Names whose shapes cannot all be
    read stay as they are, so the classification still rejects them.
    """
    # shortcut: the pieces are not checked for overlap, which would count area
    # twice. Dissolve them in SQL if a city ever publishes overlapping pieces.
    from pyspark.sql import functions as F

    keys = ["_city", "_snapshot_date", "_group", "_name"]
    named = geometry_bronze_df.withColumn(
        "_group", F.coalesce(F.trim("neighbourhood_group"), F.lit(""))
    ).withColumn("_name", F.coalesce(F.trim("neighbourhood"), F.lit("")))
    merged = (
        named.where("_name != ''")
        .groupBy(*keys)
        .agg(F.collect_list("geometry_json").alias("_shapes"), F.count("*").alias("_n"))
        .where("_n > 1 AND size(_shapes) = _n")
        .select(*keys, F.udf(_as_one_area)("_shapes").alias("_area"))
        .where("_area IS NOT NULL")
    )
    joined = (
        named.join(merged, keys)
        .dropDuplicates(keys)
        .withColumn("geometry_json", F.col("_area"))
    )
    return (
        named.join(merged, keys, "left_anti")
        .select(geometry_bronze_df.columns)
        .unionByName(joined.select(geometry_bronze_df.columns))
    )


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

    # Only a name listed in several groups carries the group in its key, so every
    # other key stays as it was. Counted on the list, not on the accepted pairs:
    # a rejected namesake must not hand its listings to the other one.
    shared = (
        list_norm.where(_name_present())
        .groupBy("city_id", "snapshot_date", F.lower("neighbourhood").alias("_lower"))
        .agg(F.countDistinct(F.lower("neighbourhood_group")).alias("_groups"))
        .where("_groups > 1")
    )
    keyed = paired.withColumn("_lower", F.lower("neighbourhood")).join(
        shared, ["city_id", "snapshot_date", "_lower"], "left"
    )
    accepted_df = keyed.select(
        "city_id",
        "snapshot_date",
        "neighbourhood",
        F.concat_ws(
            "|",
            "city_id",
            F.when(F.col("_groups").isNotNull(), F.lower("neighbourhood_group")),
            "_lower",
        ).alias("neighbourhood_key"),
        F.expr("nullif(neighbourhood_group, '')").alias("neighbourhood_group"),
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
    rejected_list = _rejected(
        rejected_list_base,
        LIST_SIDE,
        (
            ("MISSING_NAME", ~F.col("_name_ok")),
            (
                "DUPLICATE_NAME",
                (F.col("_name_ok") & (F.col("_list_rows_per_name") > 1))
                | F.col("_pairing_ambiguous"),
            ),
            ("NAME_NOT_IN_GEOMETRY", F.col("_pairing_clean_unique")),
            ("INVALID_GEOMETRY", F.col("_pairing_invalid_geometry")),
        ),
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
    rejected_geometry = _rejected(
        rejected_geometry_base,
        GEOMETRY_SIDE,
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
        ),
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
        F.expr("coalesce(trim(neighbourhood_group_cleansed), '')").alias(
            "stated_group"
        ),
        F.col("source_file_id").alias("listing_source_file_id"),
        F.col("source_run_id").alias("listing_source_run_id"),
    )
    reference = accepted_reference_df.select(
        F.col("city_id"),
        F.col("snapshot_date"),
        F.col("neighbourhood"),
        F.col("neighbourhood_key"),
        F.coalesce("neighbourhood_group", F.lit("")).alias("group_name"),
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
    ).orderBy("containing_neighbourhood", "containing_neighbourhood_key")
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
            & (F.col("l.stated_neighbourhood") == F.col("r.neighbourhood"))
            # The group decides only between namesakes (their key carries it).
            & F.expr(
                "r.neighbourhood_key = "
                "concat_ws('|', r.city_id, lower(r.neighbourhood)) "
                "OR lower(r.group_name) = lower(l.stated_group)"
            ),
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
    catalog: str,
    city_id: str = "toronto",
) -> dict[str, Any]:
    """Run the complete F10.2 flow over one city/snapshot slice.

    Resolves every destination through the environment resolver , selects both Bronze
    slices by landed identity, classifies them under the contract,
    asserts the per-side no-silent-loss and unique-key guarantees,
    atomically replaces the accepted, rejected and location-check
    slices, and returns the evidence summary. Rerunning the same
    slices replaces all three products with identical data.
    """
    from pyspark.sql import functions as F

    list_table = resolve_table(LIST_TABLE_KEY, catalog)
    geometry_table = resolve_table(GEOMETRY_TABLE_KEY, catalog)
    silver_table = resolve_table(SILVER_TABLE_KEY, catalog)
    rejected_table = resolve_table(REJECTED_TABLE_KEY, catalog)
    location_table = resolve_table(LOCATION_CHECK_TABLE_KEY, catalog)
    validated_listings_table = resolve_table(VALIDATED_LISTINGS_TABLE_KEY, catalog)

    registry = load_city_registry(repo_root())
    city = get_city(registry, city_id)
    if city is None or city.get("enabled") is not True:
        raise ValueError(
            f"city {city_id!r} is not registered and enabled in the city registry"
        )

    list_identity = loaded_slice(spark, catalog, city_id, LIST_DATASET)
    geometry_identity = loaded_slice(spark, catalog, city_id, GEOMETRY_DATASET)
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
            "A selected Bronze slice contains no rows; the "
            "load log and the Bronze tables disagree - run the Bronze "
            "flow for both neighbourhood assets first."
        )

    features = geometry_rows
    geometry_df = merge_split_shapes(geometry_df)
    geometry_rows = geometry_df.count()
    if geometry_rows < features:
        print(f"Merged {features} shapes into {geometry_rows} areas by name.")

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
        "catalog": catalog,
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
