"""One city's stops.json to Bronze and Silver (F14.2, ADR-018).

The zip is uploaded to the raw inbox like the city files, unpacked to
/Volumes/<catalog>/raw/transit/<city>/<date>/stops.json, and loaded with the
same load log. A city is loaded only when `stops: true` is set for it in
config/city_registry.yml.

Silver holds one row per stop and per airport of the newest file of a city.
Anything left out is in the rejected table with a reason.
"""

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.airbnb.city_files import unpack
from src.airbnb.ingestion import write_snapshot
from src.airbnb.loader import decide, find_snapshot
from src.airbnb.row_quality import annotate_row_quality, extract_row_validation_policy
from src.common.city_registry import get_city, load_city_registry
from src.common.environment import repo_root, resolve_table, validate_catalog
from src.common.file_hash import file_sha256
from src.common.provenance import (
    PROVENANCE_COLUMNS,
    build_provenance_columns,
    build_run_id,
)
from src.quality.contract_loader import load_contract
from src.transport.stops import FILE, NAME_TAGS, transport_settings

DATASET = "stops"
RULES = "stops_rules"
# The same stop mapped twice, or the two platforms of a tram stop.
SAME_STOP_METRES = 200
RAIL = ("station", "halt")
TYPE_ORDER = {"node": 0, "way": 1, "relation": 2}

BRONZE_SCHEMA = (
    "element_kind STRING, osm_type STRING, osm_id STRING, "
    "latitude STRING, longitude STRING, tags_json STRING"
)
SILVER_SCHEMA = (
    "city_id STRING, snapshot_date STRING, stop_key STRING, stop_name STRING, "
    "stop_type STRING, iata_code STRING, latitude DOUBLE, longitude DOUBLE, "
    "is_main_station BOOLEAN, is_main_airport BOOLEAN, source_file_id STRING"
)
REJECTED_SCHEMA = (
    "city_id STRING, snapshot_date STRING, stop_key STRING, stop_name STRING, "
    "stop_type STRING, rejection_reason STRING, source_file_id STRING"
)


def bronze_rows(content: dict) -> list[dict]:
    """The elements of a file as they are, one row each."""

    def text(value: Any) -> str | None:
        return None if value is None else str(value)

    rows = []
    for kind, key in (("stop", "elements"), ("airport", "airports")):
        for element in content[key]:
            place = element.get("center", element)
            rows.append(
                {
                    "element_kind": kind,
                    "osm_type": element.get("type"),
                    "osm_id": text(element.get("id")),
                    "latitude": text(place.get("lat")),
                    "longitude": text(place.get("lon")),
                    "tags_json": json.dumps(
                        element.get("tags", {}), ensure_ascii=False, sort_keys=True
                    ),
                }
            )
    return rows


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Straight-line distance between two (latitude, longitude) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    half = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(half))


def _position(row: dict) -> tuple[float, float] | None:
    try:
        lat, lon = float(row["latitude"]), float(row["longitude"])
    except (TypeError, ValueError):
        return None
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


def _order(row: dict) -> tuple:
    return TYPE_ORDER.get(row["osm_type"], 3), int(row["osm_id"] or 0)


def clean(
    rows: list[dict], settings: dict, centre: tuple[float, float]
) -> tuple[list[dict], list[dict]]:
    """Bronze rows of one city to (Silver rows, rejected rows)."""
    accepted: list[dict] = []
    rejected: list[dict] = []
    same_name: dict[tuple, list[dict]] = {}
    airports: set[str] = set()
    not_public = {entry.casefold() for entry in settings.get("not_public", [])}

    for row in sorted(rows, key=lambda r: (r["element_kind"], _order(r))):
        tags = json.loads(row["tags_json"])
        airport = row["element_kind"] == "airport"
        name = " ".join(tags.get("name", "").split()) or None
        stop = {
            "stop_key": f"{row['osm_type']}/{row['osm_id']}",
            "stop_name": name,
            "stop_type": "airport" if airport else tags.get("railway"),
        }
        names = {tags.get(tag, "").strip().casefold() for tag in NAME_TAGS} - {""}
        heritage = (
            tags.get("usage") == "tourism"
            or tags.get("railway:preserved") == "yes"
            or not settings.get("public_rail", True)
            or stop["stop_key"] in not_public
            or bool(names & not_public)
        )
        position = _position(row)
        reason = None
        if position is None:
            reason = "MISSING_POSITION"
        elif airport:
            code = tags.get("iata")
            if code in airports:
                reason = "DUPLICATE"
            airports.add(code)
        elif heritage:
            reason = "NOT_PUBLIC_TRANSPORT"
        elif name:
            key = name.casefold(), stop["stop_type"] in RAIL
            for other in same_name.setdefault(key, []):
                if metres(position, other["position"]) <= SAME_STOP_METRES:
                    reason = "DUPLICATE"
                    other["names"] |= names
                    break
        if reason:
            rejected.append({**stop, "rejection_reason": reason})
            continue
        kept = {
            **stop,
            "iata_code": tags.get("iata") if airport else None,
            "latitude": position[0],
            "longitude": position[1],
            "is_main_station": False,
            "is_main_airport": False,
            "position": position,
            "names": names,
        }
        accepted.append(kept)
        if not airport and name:
            same_name[name.casefold(), stop["stop_type"] in RAIL].append(kept)

    _mark_main(accepted, settings, centre)
    for row in accepted:
        del row["position"], row["names"]
    return accepted, rejected


def _mark_main(stops: list[dict], settings: dict, centre: tuple[float, float]) -> None:
    """Flag the city's main airport and main station: the first listed that is there.

    A main station is a train station or halt, never a tram stop of that name.
    Of several with one name, the one closest to the city centre.
    """
    for code in settings["airports"]:
        found = [s for s in stops if s["iata_code"] == code]
        if found:
            found[0]["is_main_airport"] = True
            break
    for name in settings["main_stations"]:
        found = [
            s for s in stops if s["stop_type"] in RAIL and name.casefold() in s["names"]
        ]
        if found:
            best = min(found, key=lambda s: metres(centre, s["position"]))
            best["is_main_station"] = True
            break


def ensure_tables(spark: Any, catalog: str) -> None:
    """Gold reads the stops table, so it exists before any city has stops."""
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.silver")
    for key, schema in (
        ("stops_silver", SILVER_SCHEMA),
        ("stops_silver_rejected", REJECTED_SCHEMA),
    ):
        table = resolve_table(key, catalog)
        spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({schema})")


def _replace_city(spark, table: str, schema: str, city_id: str, rows: list) -> None:
    names = [field.split()[0] for field in schema.split(", ")]
    df = spark.createDataFrame(
        [tuple(row.get(n) for n in names) for row in rows], schema
    )
    writer = df.write.format("delta").mode("overwrite")
    writer.option("replaceWhere", f"city_id = '{city_id}'").saveAsTable(table)


def _bronze(
    spark, table: str, city_id: str, day: str, path: str, rows: list, file_hash: str
) -> str:
    from pyspark.sql import functions as F

    contract = load_contract(repo_root() / "contracts/transport/bronze_stops.yml")
    required, dates = extract_row_validation_policy(contract, "bronze_stops")
    names = [field.split()[0] for field in BRONZE_SCHEMA.split(", ")]
    df = spark.createDataFrame(
        [tuple(row[n] for n in names) for row in rows], BRONZE_SCHEMA
    )
    df = annotate_row_quality(df, required, dates)
    run_id = build_run_id()
    provenance = build_provenance_columns(
        source="openstreetmap",
        city=city_id,
        snapshot_date=day,
        raw_path=path,
        run_id=run_id,
        source_file_id=file_hash,
        file_hash_sha256=file_hash,
    )
    for column in PROVENANCE_COLUMNS:
        df = df.withColumn(column, F.lit(provenance[column.lstrip("_")]))
    write_snapshot(df, table, city_id, day, "_city", "_snapshot_date")
    return run_id


def load_stops(
    spark: Any,
    catalog: str,
    city_id: str,
    log: Any,
    mode: str = "new",
    raw: str | None = None,
) -> None:
    """Unpack, load and clean the newest stops file of one city."""
    if raw is None:
        raw = f"/Volumes/{validate_catalog(catalog)}/raw"
        # A folder cannot be made beside the volumes, only a volume.
        if not Path(raw, "transit").is_dir():
            spark.sql(f"CREATE VOLUME IF NOT EXISTS {catalog}.raw.transit")
    unpack(f"{raw}/inbox", f"{raw}/transit", city_id, expected={FILE}, suffix="-stops")
    day = find_snapshot(f"{raw}/transit", city_id)
    path = Path(raw) / "transit" / city_id / day / FILE
    file_hash = file_sha256(path)
    settings = transport_settings()[city_id]
    # A second log row keeps the settings the file was cleaned with, so a changed
    # station list loads the same file again. Its own row: older code still
    # reads the file's row after a rollback.
    rules = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    action = decide(log.read(city_id, day, DATASET), file_hash)
    loaded = log.read(city_id, day, RULES) or {}
    if mode == "new" and action == "skip" and loaded.get("file_hash_sha256") == rules:
        print(f"{DATASET}: skipped, same file and settings already loaded")
        return

    city = get_city(load_city_registry(repo_root()), city_id)
    content = json.loads(path.read_text("utf-8"))
    if content["city"] != city_id:
        raise ValueError(f"{path}: the file is of another city")
    rows = bronze_rows(content)
    run_id = _bronze(
        spark,
        resolve_table("stops_bronze", catalog),
        city_id,
        day,
        str(path),
        rows,
        file_hash,
    )
    accepted, rejected = clean(
        rows,
        settings,
        (city["latitude"], city["longitude"]),
    )
    if len(accepted) + len(rejected) != len(rows):
        raise AssertionError(f"{city_id}: stops were lost between Bronze and Silver")
    if not any(row["is_main_airport"] for row in accepted):
        raise AssertionError(f"{city_id}: the stops file has none of its airports")
    if settings["main_stations"] and not any(r["is_main_station"] for r in accepted):
        raise AssertionError(f"{city_id}: the stops file has none of its main stations")

    slice_ = {"city_id": city_id, "snapshot_date": day, "source_file_id": file_hash}
    for key, schema, found in (
        ("stops_silver", SILVER_SCHEMA, accepted),
        ("stops_silver_rejected", REJECTED_SCHEMA, rejected),
    ):
        _replace_city(
            spark,
            resolve_table(key, catalog),
            schema,
            city_id,
            [{**row, **slice_} for row in found],
        )
    airports = sum(row["stop_type"] == "airport" for row in accepted)
    station = next((r["stop_name"] for r in accepted if r["is_main_station"]), None)
    counts = {
        "stops_bronze": len(rows),
        "stops": len(accepted) - airports,
        "airports": airports,
        "stops_rejected": len(rejected),
        "main_station": station,
    }
    log.write(
        {
            "city": city_id,
            "snapshot_date": day,
            "dataset": DATASET,
            "file_name": FILE,
            "file_hash_sha256": file_hash,
            "status": "success",
            "row_count": len(rows),
            "invalid_row_count": len(rejected),
            "run_id": run_id,
            "loaded_at_utc": datetime.now(UTC).isoformat(),
        }
    )
    log.write(
        {
            "city": city_id,
            "snapshot_date": day,
            "dataset": RULES,
            "status": "success",
            "file_hash_sha256": rules,
            "loaded_at_utc": datetime.now(UTC).isoformat(),
        }
    )
    # The release prints lines of this shape.
    print(f"{city_id} {day}: {counts}")
