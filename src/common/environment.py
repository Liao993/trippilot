"""Table names.

The job passes the catalog as a setting. Which account may write to which
catalog is decided by Databricks permissions.
"""

import re
from pathlib import Path


def repo_root() -> Path:
    """Locate the repository root from this module's own location."""
    for parent in Path(__file__).resolve().parents:
        if (parent / "src").is_dir() and (parent / "config").is_dir():
            return parent
    raise RuntimeError("Cannot locate the TripPilot repository root.")


# schema.table per logical name; the same in every catalog.
TABLES = {
    "bronze": "bronze.airbnb_listings_bronze",
    # F12: one row per city, snapshot and dataset (src/airbnb/loader.py).
    "load_log": "bronze.load_log",
    # F07.2: two more separate Bronze data products - the neighbourhood
    # CSV/GeoJSON assets are never conflated with the detailed facts
    # tables above.
    "neighbourhoods_bronze": "bronze.airbnb_neighbourhoods_bronze",
    "neighbourhood_geometry_bronze": ("bronze.airbnb_neighbourhood_geometry_bronze"),
    # F09.1: normalized detailed-listings Silver - the contract-driven
    # Bronze projection (standardized names, explicit types, retained
    # lineage).
    "listings_silver": "silver.airbnb_listings_silver",
    # F09.2: the business-validated accepted product (unique composite
    # keys, rules passed) and the rejected dispositions (rule failures
    # and duplicate outcomes) with their reason codes.
    "listings_silver_validated": "silver.airbnb_listings_silver_validated",
    "listings_silver_rejected": "silver.airbnb_listings_silver_rejected",
    # F10.2: the neighbourhood reference & geometry Silver product - the
    # official list and boundary shapes combined into ONE validated
    # reference with lineage to both Bronzes; its rejected dispositions;
    # and the read-only listing location check (a warning product that
    # never modifies the F09 tables).
    "neighbourhoods_silver": "silver.airbnb_neighbourhoods_silver",
    "neighbourhoods_silver_rejected": ("silver.airbnb_neighbourhoods_silver_rejected"),
    "listing_location_check": "silver.airbnb_listing_location_check",
    # F14.2: stations, tram stops and airports from OpenStreetMap.
    "cities": "silver.cities",
    "stops_bronze": "bronze.osm_stops_bronze",
    "stops_silver": "silver.osm_stops_silver",
    "stops_silver_rejected": "silver.osm_stops_silver_rejected",
}


def validate_catalog(catalog: str) -> str:
    """The catalog name goes into SQL, so only a project catalog is accepted."""
    if not re.fullmatch(r"trippilot_[a-z]+", str(catalog)):
        raise ValueError(f"Not a TripPilot catalog: {catalog!r}")
    return catalog


def resolve_table(logical_name: str, catalog: str) -> str:
    """The full table name of one logical table in one catalog."""
    if logical_name not in TABLES:
        raise ValueError(
            f"Unknown table name: {logical_name!r}. Expected one of {sorted(TABLES)}."
        )
    return f"{validate_catalog(catalog)}.{TABLES[logical_name]}"
