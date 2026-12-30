"""One Python step of the pipeline job (databricks.yml).

Usage: python src/pipeline.py <silver|check> <catalog> [new|all]

`silver` loads every enabled city with new files (`all`: every enabled city) up
to Silver, and the stops of the cities with `stops: true`. A failed city does not stop the others, and only a city whose Silver
rows add up is marked ready. dbt builds Gold from ready cities, once.
`check` then compares Gold with Silver and names every failed city.
"""

import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

# The job runs this file directly, so the repo root is not on the path yet.
_FILE = globals().get("__file__") or sys.argv[0]
sys.path.insert(0, str(Path(_FILE).resolve().parents[1]))

from src.airbnb.city_files import unpack
from src.airbnb.listings_silver import run_listings_silver_transform
from src.airbnb.listings_validation import run_listings_validation
from src.airbnb.loader import (
    LoadLog,
    check_files,
    find_snapshot,
    load_city,
    load_datasets,
    loaded_slice,
)
from src.airbnb.neighbourhoods_silver import run_neighbourhoods_silver
from src.common.city_registry import (
    city_rows,
    get_enabled_cities,
    get_stops_cities,
    load_city_registry,
)
from src.common.environment import repo_root, resolve_table, validate_catalog
from src.transport.load_stops import ensure_tables, load_stops


def find_silver_problems(counts: dict[str, int]) -> list[str]:
    """What must add up from Bronze to Silver before a city may reach Gold."""
    rules = {
        "accepted is not empty": counts["accepted"] > 0,
        "bronze = accepted + rejected": counts["bronze"]
        == counts["accepted"] + counts["rejected"],
        "every accepted listing is location checked": counts["location_check"]
        == counts["accepted"],
        "every listed neighbourhood is in silver": counts["neighbourhoods"]
        == counts["listed_neighbourhoods"],
    }
    return [rule for rule, holds in rules.items() if not holds]


def find_count_problems(counts: dict[str, int]) -> list[str]:
    """What must add up from Bronze to Gold for one city."""
    rules = {
        "gold listings = accepted": counts["gold_listings"] == counts["accepted"],
        "gold has no duplicate listing": counts["gold_listing_ids"]
        == counts["gold_listings"],
        "gold neighbourhoods = silver": counts["gold_neighbourhoods"]
        == counts["neighbourhoods"],
        # Only there for a city with stops switched on.
        "every placed listing has a stop distance": not counts.get(
            "gold_without_distance"
        ),
    }
    gold = [rule for rule, holds in rules.items() if not holds]
    return find_silver_problems(counts) + gold


def _rows(spark, table: str, where: str, column: str = "*") -> int:
    query = f"SELECT count({column}) FROM {table} WHERE {where}"
    return spark.sql(query).collect()[0][0]


# A fully blank line in neighbourhoods.csv names no neighbourhood (Berlin has one).
NAMED = (
    "NOT (coalesce(trim(neighbourhood), '') = '' "
    "AND coalesce(trim(neighbourhood_group), '') = '')"
)


def listed_neighbourhoods(
    spark, names: str, shapes: str, listings: str, city_id: str, snapshot: str
) -> int:
    """The listed neighbourhoods Silver must hold (ADR-019).

    A listed name with no area and no listing is not one: Tasmania lists "No usual
    address". It stays in the rejected table. A name that listings use still counts.
    """

    def same(column: str, other: str) -> str:
        return f"coalesce(trim(o.{other}), '') = coalesce(trim(n.{column}), '')"

    slice_ = "o._city = n._city AND o._snapshot_date = n._snapshot_date"
    query = f"""
        SELECT count(*) FROM {names} n
        WHERE n._city = '{city_id}' AND n._snapshot_date = '{snapshot}' AND {NAMED}
          AND (
            coalesce(trim(n.neighbourhood), '') = ''
            OR EXISTS (
              SELECT 1 FROM {shapes} o WHERE {slice_} AND o.geometry_json IS NOT NULL
                AND {same("neighbourhood", "neighbourhood")}
                AND {same("neighbourhood_group", "neighbourhood_group")})
            OR EXISTS (
              SELECT 1 FROM {listings} o WHERE {slice_}
                AND {same("neighbourhood", "neighbourhood_cleansed")})
          )
    """
    return spark.sql(query).collect()[0][0]


def silver_counts(spark, catalog: str, city_id: str, snapshot: str) -> dict[str, int]:
    silver = f"city_id = '{city_id}' AND snapshot_date = '{snapshot}'"
    bronze = f"_city = '{city_id}' AND _snapshot_date = '{snapshot}'"

    def rows(table_key: str, where: str = silver) -> int:
        return _rows(spark, resolve_table(table_key, catalog), where)

    return {
        "bronze": rows("bronze", bronze),
        "accepted": rows("listings_silver_validated"),
        "rejected": rows("listings_silver_rejected"),
        "location_check": rows("listing_location_check"),
        # Counted at the source: a name rejected on the way must fail the city.
        "listed_neighbourhoods": listed_neighbourhoods(
            spark,
            resolve_table("neighbourhoods_bronze", catalog),
            resolve_table("neighbourhood_geometry_bronze", catalog),
            resolve_table("bronze", catalog),
            city_id,
            snapshot,
        ),
        "neighbourhoods": rows("neighbourhoods_silver"),
    }


def stop_counts(spark, catalog: str, city_id: str, slice_: str) -> dict[str, int]:
    """Stops in Silver, and placed Gold listings that miss their distance."""
    stops = _rows(
        spark,
        resolve_table("stops_silver", catalog),
        f"city_id = '{city_id}' AND stop_type <> 'airport'",
    )
    missing = _rows(
        spark,
        f"{catalog}.gold.fct_listing_snapshot",
        f"{slice_} AND latitude IS NOT NULL AND longitude IS NOT NULL "
        "AND nearest_stop_distance_m IS NULL",
    )
    return {"silver_stops": stops, "gold_without_distance": missing if stops else 0}


def check_city(spark, catalog: str, city_id: str, with_stops: bool = False) -> None:
    """Fail when rows were lost or doubled on the way to Gold."""
    snapshot = loaded_slice(spark, catalog, city_id, "listings")["snapshot_date"]
    slice_ = f"city_id = '{city_id}' AND snapshot_date = '{snapshot}'"
    fct = f"{catalog}.gold.fct_listing_snapshot"
    dim = f"{catalog}.gold.dim_neighbourhood"
    counts = silver_counts(spark, catalog, city_id, snapshot) | {
        "gold_listings": _rows(spark, fct, slice_),
        "gold_listing_ids": _rows(spark, fct, slice_, "DISTINCT listing_id"),
        "gold_neighbourhoods": _rows(spark, dim, f"city_id = '{city_id}'"),
    }
    if with_stops:
        counts |= stop_counts(spark, catalog, city_id, slice_)
    print(f"{city_id} {snapshot}: {counts}")
    problems = find_count_problems(counts)
    if problems:
        raise AssertionError(f"Final check failed: {problems}")


def log_row(
    city_id: str, snapshot_date: str, dataset: str, status: str, file_hash: str = ""
) -> dict:
    """A load log row of the pipeline itself.

    `ready` (one per city and date): Gold reads only the successful ones.
    `last_run` (one per city, no date): what the final check reports.
    """
    return {
        "city": city_id,
        "snapshot_date": snapshot_date,
        "dataset": dataset,
        "status": status,
        "file_hash_sha256": file_hash,
        "loaded_at_utc": datetime.now(UTC).isoformat(),
    }


def write_cities(spark, catalog: str, registry) -> None:
    """The city list for Gold. The registry stays the only place to edit it."""
    table = resolve_table("cities", catalog)
    spark.createDataFrame(city_rows(registry)).write.mode("overwrite").saveAsTable(
        table
    )


def newest_files(catalog: str, city_id: str) -> tuple[str, str]:
    """Unpack uploaded zips; the newest date of a city and its file hashes."""
    raw = f"/Volumes/{catalog}/raw"
    unpack(f"{raw}/inbox", f"{raw}/airbnb", city_id)
    snapshot = find_snapshot(f"{raw}/airbnb", city_id)
    files = check_files(f"{raw}/airbnb/{city_id}/{snapshot}", load_datasets())
    return snapshot, " ".join(sorted(file["hash"] for file in files.values()))


def transform(spark, catalog: str, city_id: str) -> None:
    """One city from raw files to checked Silver."""
    load_city(spark, city_id, catalog)
    run_listings_silver_transform(spark, catalog, city_id)
    run_listings_validation(spark, catalog, city_id)
    run_neighbourhoods_silver(spark, catalog, city_id)
    snapshot = loaded_slice(spark, catalog, city_id, "listings")["snapshot_date"]
    counts = silver_counts(spark, catalog, city_id, snapshot)
    print(f"{city_id} {snapshot}: {counts}")
    if problems := find_silver_problems(counts):
        raise AssertionError(f"Silver check failed: {problems}")


def run_cities(
    spark, catalog: str, cities: list[str], mode: str, log, stops=frozenset()
) -> None:
    """One city after another; a failed one is named and left out of Gold."""
    failed = []
    for city_id in cities:
        print(f"== {city_id}")
        log.write(log_row(city_id, "", "last_run", "failed"))
        try:
            snapshot, hashes = newest_files(catalog, city_id)
            ready = log.read(city_id, snapshot, "ready") or {}
            done = (ready.get("status"), ready.get("file_hash_sha256")) == (
                "success",
                hashes,
            )
            if mode == "new" and done:
                print(f"{city_id}: skipped, no new files")
            else:
                log.write(log_row(city_id, snapshot, "ready", "running"))
                transform(spark, catalog, city_id)
                log.write(log_row(city_id, snapshot, "ready", "success", hashes))
            # After the listings are ready: a bad stops file fails the run but
            # does not take the city out of Gold.
            if city_id in stops:
                load_stops(spark, catalog, city_id, log, mode)
            log.write(log_row(city_id, "", "last_run", "success"))
        except Exception:  # noqa: BLE001 - any city error
            traceback.print_exc()  # Stays in the Databricks run, not the public log.
            failed.append(city_id)
    if failed:
        print(f"FAILED: {', '.join(failed)}")


def check_cities(
    spark, catalog: str, cities: list[str], log, stops=frozenset()
) -> None:
    """Check Gold for every city that reached it, then name all failed cities."""
    failed = []
    for city_id in cities:
        if (log.read(city_id, "", "last_run") or {}).get("status") != "success":
            failed.append(city_id)
            continue
        try:
            check_city(spark, catalog, city_id, city_id in stops)
        except Exception:  # noqa: BLE001 - any city error
            traceback.print_exc()
            failed.append(city_id)
    if failed:
        message = f"FAILED: {', '.join(failed)}"
        print(message)
        raise AssertionError(message)


def main(argv: list[str]) -> None:
    mode = argv[2] if len(argv) == 3 else "new"
    known = len(argv) in (2, 3) and argv[0] in ("silver", "check")
    if not known or mode not in ("new", "all"):
        raise SystemExit("usage: pipeline.py <silver|check> <catalog> [new|all]")
    from pyspark.sql import SparkSession

    step, catalog = argv[0], validate_catalog(argv[1])
    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.bronze")
    log = LoadLog(spark, resolve_table("load_log", catalog))
    log.ensure()
    registry = load_city_registry(repo_root())
    cities = get_enabled_cities(registry)
    stops = set(get_stops_cities(registry))
    if step == "silver":
        ensure_tables(spark, catalog)
        write_cities(spark, catalog, registry)
        run_cities(spark, catalog, cities, mode, log, stops)
    else:
        check_cities(spark, catalog, cities, log, stops)


if __name__ == "__main__":
    main(sys.argv[1:])
