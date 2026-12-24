"""One Python step of the pipeline job (databricks.yml).

Usage: python src/pipeline.py <step> <catalog> <city_id>
"""

import sys
from pathlib import Path

# The job runs this file directly, so the repo root is not on the path yet.
_FILE = globals().get("__file__") or sys.argv[0]
sys.path.insert(0, str(Path(_FILE).resolve().parents[1]))

from src.airbnb.city_files import unpack
from src.airbnb.listings_silver import run_listings_silver_transform
from src.airbnb.listings_validation import run_listings_validation
from src.airbnb.loader import load_city, loaded_slice
from src.airbnb.neighbourhoods_silver import run_neighbourhoods_silver
from src.common.environment import resolve_table, validate_catalog


def find_count_problems(counts: dict[str, int]) -> list[str]:
    """What must add up from Bronze to Gold for one city."""
    rules = {
        "accepted is not empty": counts["accepted"] > 0,
        "bronze = accepted + rejected": counts["bronze"]
        == counts["accepted"] + counts["rejected"],
        "every accepted listing is location checked": counts["location_check"]
        == counts["accepted"],
        "gold listings = accepted": counts["gold_listings"] == counts["accepted"],
        "gold has no duplicate listing": counts["gold_listing_ids"]
        == counts["gold_listings"],
        "every listed neighbourhood is in silver": counts["neighbourhoods"]
        == counts["listed_neighbourhoods"],
        "gold neighbourhoods = silver": counts["gold_neighbourhoods"]
        == counts["neighbourhoods"],
    }
    return [rule for rule, holds in rules.items() if not holds]


def check(spark, catalog: str, city_id: str) -> None:
    """Fail the job when rows were lost or doubled on the way to Gold."""
    snapshot = loaded_slice(spark, catalog, city_id, "listings")["snapshot_date"]

    def rows(table: str, where: str, column: str = "*") -> int:
        query = f"SELECT count({column}) FROM {table} WHERE {where}"
        return spark.sql(query).collect()[0][0]

    city = f"city_id = '{city_id}'"
    slice_ = f"{city} AND snapshot_date = '{snapshot}'"
    gold_fct = f"{catalog}.gold.fct_listing_snapshot"
    counts = {
        "bronze": rows(
            resolve_table("bronze", catalog),
            f"_city = '{city_id}' AND _snapshot_date = '{snapshot}'",
        ),
        "accepted": rows(resolve_table("listings_silver_validated", catalog), slice_),
        "rejected": rows(resolve_table("listings_silver_rejected", catalog), slice_),
        "location_check": rows(
            resolve_table("listing_location_check", catalog), slice_
        ),
        # Counted at the source: a name rejected on the way must fail the job.
        "listed_neighbourhoods": rows(
            resolve_table("neighbourhoods_bronze", catalog),
            f"_city = '{city_id}' AND _snapshot_date = '{snapshot}'",
        ),
        "neighbourhoods": rows(resolve_table("neighbourhoods_silver", catalog), slice_),
        "gold_listings": rows(gold_fct, slice_),
        "gold_listing_ids": rows(gold_fct, slice_, "DISTINCT listing_id"),
        "gold_neighbourhoods": rows(f"{catalog}.gold.dim_neighbourhood", city),
    }
    print(f"{city_id} {snapshot}: {counts}")
    problems = find_count_problems(counts)
    if problems:
        raise AssertionError(f"Final check failed: {problems}")


def load(spark, catalog: str, city_id: str) -> None:
    """Unpack uploaded zips of the city, then load its newest files into Bronze."""
    raw = f"/Volumes/{validate_catalog(catalog)}/raw"
    unpack(f"{raw}/inbox", f"{raw}/airbnb", city_id)
    load_city(spark, city_id, catalog)


STEPS = {
    "load": load,
    "listings": run_listings_silver_transform,
    "validate": run_listings_validation,
    "neighbourhoods": run_neighbourhoods_silver,
    "check": check,
}


def main(argv: list[str]) -> None:
    if len(argv) != 3 or argv[0] not in STEPS:
        raise SystemExit(f"usage: pipeline.py <{'|'.join(STEPS)}> <catalog> <city_id>")
    from pyspark.sql import SparkSession

    step, catalog, city_id = argv
    STEPS[step](SparkSession.builder.getOrCreate(), catalog, city_id)


if __name__ == "__main__":
    main(sys.argv[1:])
