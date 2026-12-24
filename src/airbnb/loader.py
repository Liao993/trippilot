"""The one Bronze loader: every city and file, one load log.

Files live at /Volumes/<catalog>/raw/airbnb/<city>/<date>/ under their
published names. The date folder is the snapshot date. All files are checked
before the first one is loaded. The load log holds one row per city, snapshot
and dataset: the same file again is skipped, a changed file is refused.
"""

import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from src.airbnb.geojson_reader import parse_geojson_features
from src.airbnb.ingestion import write_snapshot
from src.airbnb.row_quality import annotate_row_quality, extract_row_validation_policy
from src.airbnb.source_inspection import (
    check_required_columns,
    inspect_csv_gz_header,
    inspect_csv_header,
    inspect_geojson,
    verify_gzip_integrity,
)
from src.common.city_registry import get_city, load_city_registry
from src.common.environment import (
    catalog_for,
    repo_root,
    resolve_table,
    validate_destination,
)
from src.common.file_hash import file_sha256
from src.common.provenance import (
    PROVENANCE_COLUMNS,
    build_provenance_columns,
    build_run_id,
)
from src.quality.contract_loader import get_table_rules, load_contract

READ_OPTIONS = {
    "header": True,
    "inferSchema": False,
    "multiLine": True,
    "escape": '"',
}

LOG_COLUMNS = {
    "city": "STRING",
    "snapshot_date": "STRING",
    "dataset": "STRING",
    "file_name": "STRING",
    "file_hash_sha256": "STRING",
    "status": "STRING",
    "row_count": "BIGINT",
    "invalid_row_count": "BIGINT",
    "run_id": "STRING",
    "loaded_at_utc": "STRING",
    "error_message": "STRING",
}
LOG_KEY = ("city", "snapshot_date", "dataset")


class LoadLog:
    """The load log table of one catalog."""

    def __init__(self, spark: Any, table: str) -> None:
        self.spark = spark
        self.table = table

    def ensure(self) -> None:
        columns = ", ".join(f"{name} {kind}" for name, kind in LOG_COLUMNS.items())
        self.spark.sql(f"CREATE TABLE IF NOT EXISTS {self.table} ({columns})")

    def rows(self, city: str, dataset: str) -> list[dict[str, Any]]:
        found = self.spark.sql(
            f"SELECT * FROM {self.table} WHERE city = :city AND dataset = :dataset",
            args={"city": city, "dataset": dataset},
        ).collect()
        return [row.asDict() for row in found]

    def read(self, city: str, snapshot_date: str, dataset: str) -> dict | None:
        for row in self.rows(city, dataset):
            if row["snapshot_date"] == snapshot_date:
                return row
        return None

    def write(self, row: dict[str, Any]) -> None:
        source = ", ".join(
            f"CAST(:{name} AS {kind}) AS {name}" for name, kind in LOG_COLUMNS.items()
        )
        on = " AND ".join(f"t.{name} = s.{name}" for name in LOG_KEY)
        self.spark.sql(
            f"MERGE INTO {self.table} t USING (SELECT {source}) s ON {on} "
            "WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *",
            args={name: row.get(name) for name in LOG_COLUMNS},
        )


def pick_latest(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The successful load with the newest snapshot date."""
    done = [row for row in rows if row["status"] == "success"]
    if not done:
        raise ValueError("No successful load in the load log; run the loader first")
    return max(done, key=lambda row: row["snapshot_date"])


def loaded_slice(
    spark: Any, run_mode: str, city_id: str, dataset: str
) -> dict[str, str]:
    """The city/snapshot/file that the later steps read from Bronze."""
    log = LoadLog(spark, resolve_table("load_log", run_mode))
    row = pick_latest(log.rows(city_id, dataset))
    return {
        "city_id": city_id,
        "snapshot_date": row["snapshot_date"],
        "source_file_id": row["file_hash_sha256"],
    }


def load_datasets() -> dict[str, dict[str, str]]:
    """The files every city has, from config/project.yml."""
    with (repo_root() / "config" / "project.yml").open() as file:
        return yaml.safe_load(file)["sources"]["airbnb"]["datasets"]


def find_snapshot(
    raw_root: str | Path, city_id: str, snapshot_date: str | None = None
) -> str:
    """The requested date folder of a city, or its newest one."""
    city_dir = Path(raw_root) / city_id
    if snapshot_date is None:
        dates = sorted(
            path.name
            for path in city_dir.glob("*")
            if path.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.name)
        )
        if not dates:
            raise ValueError(f"{city_dir}: no <YYYY-MM-DD> folder found")
        snapshot_date = dates[-1]
    date.fromisoformat(snapshot_date)
    if not (city_dir / snapshot_date).is_dir():
        raise ValueError(f"{city_dir / snapshot_date}: folder not found")
    return snapshot_date


def _rules(dataset: str) -> tuple[dict, list[str], list[str]]:
    contract = load_contract(repo_root() / f"contracts/airbnb/bronze_{dataset}.yml")
    key = f"bronze_{dataset}"
    required, dates = extract_row_validation_policy(contract, key)
    return get_table_rules(contract, key), required, dates


def check_files(folder: str | Path, datasets: dict) -> dict[str, dict[str, Any]]:
    """Refuse a missing, damaged or wrong file. Returns columns and hash per file."""
    checked = {}
    for dataset, settings in datasets.items():
        path = Path(folder) / settings["file"]
        if not path.is_file():
            raise ValueError(f"{path}: file not found")
        if path.name.endswith(".csv.gz"):
            verify_gzip_integrity(path)
            facts = inspect_csv_gz_header(path)
        elif path.suffix == ".csv":
            facts = inspect_csv_header(path)
        else:
            facts = inspect_geojson(path)
        columns = facts["columns"]
        missing = check_required_columns(
            columns, _rules(dataset)[0]["required_columns"]
        )
        if missing:
            raise ValueError(f"{path}: required columns missing: {missing}")
        checked[dataset] = {
            "path": str(path),
            "columns": columns,
            "hash": file_sha256(path),
        }
    return checked


def decide(entry: dict[str, Any] | None, file_hash: str) -> str:
    """'load' or 'skip' for one file, given its load log row."""
    if entry is None or entry["status"] != "success":
        return "load"
    if entry["file_hash_sha256"] == file_hash:
        return "skip"
    raise ValueError(
        f"{entry.get('dataset')}: a different file was already loaded for this city "
        "and date. A landed file never changes: put a newer file in its own date folder"
    )


def _read(spark: Any, path: str, columns: list[str]):
    """Read one source file with every value kept as a string."""
    if path.endswith(".geojson"):
        rows = parse_geojson_features(path, property_keys=columns)
        schema = ", ".join(f"`{name}` STRING" for name in [*columns, "geometry_json"])
        return spark.createDataFrame(rows, schema)
    return spark.read.options(**READ_OPTIONS).csv(path)


def _slice_count(spark: Any, table: str, city_id: str, snapshot_date: str) -> int:
    if not spark.catalog.tableExists(table):
        return 0
    return (
        spark.table(table)
        .where(f"_city = '{city_id}' AND _snapshot_date = '{snapshot_date}'")
        .count()
    )


def load_city(
    spark: Any,
    city_id: str,
    run_mode: str = "test",
    snapshot_date: str | None = None,
    raw_root: str | Path | None = None,
    log: Any = None,
) -> dict[str, str]:
    """Load one city snapshot into Bronze. Returns loaded/skipped per dataset."""
    from pyspark.sql import functions as F

    city = get_city(load_city_registry(repo_root()), city_id)
    if city is None or city.get("enabled") is not True:
        raise ValueError(f"city {city_id!r} is not registered and enabled")

    catalog = catalog_for(run_mode)
    raw_root = raw_root or f"/Volumes/{catalog}/raw/airbnb"
    snapshot_date = find_snapshot(raw_root, city_id, snapshot_date)
    datasets = load_datasets()
    files = check_files(Path(raw_root) / city_id / snapshot_date, datasets)

    if log is None:
        for schema in ("bronze", "silver"):
            spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
        log = LoadLog(spark, resolve_table("load_log", run_mode))
        log.ensure()

    # Refuse a changed file before any table is touched.
    entries = {name: log.read(city_id, snapshot_date, name) for name in datasets}
    actions = {name: decide(entries[name], files[name]["hash"]) for name in datasets}

    run_id = build_run_id()
    result = {}
    for dataset, settings in datasets.items():
        file = files[dataset]
        table = validate_destination(
            resolve_table(settings["table_key"], run_mode), run_mode
        )
        # The log alone is not enough: the table may have been rebuilt since.
        if actions[dataset] == "skip" and (
            _slice_count(spark, table, city_id, snapshot_date)
            == entries[dataset]["row_count"]
        ):
            result[dataset] = "skipped"
            print(f"{dataset}: skipped, same file already loaded")
            continue

        entry = {
            "city": city_id,
            "snapshot_date": snapshot_date,
            "dataset": dataset,
            "file_name": settings["file"],
            "file_hash_sha256": file["hash"],
            "run_id": run_id,
        }
        try:
            _, required, date_fields = _rules(dataset)
            df = annotate_row_quality(
                _read(spark, file["path"], file["columns"]), required, date_fields
            )
            provenance = build_provenance_columns(
                source="insideairbnb",
                city=city_id,
                snapshot_date=snapshot_date,
                raw_path=file["path"],
                run_id=run_id,
                source_file_id=file["hash"],
                file_hash_sha256=file["hash"],
            )
            for column in PROVENANCE_COLUMNS:
                df = df.withColumn(column, F.lit(provenance[column.lstrip("_")]))
            rows = df.count()
            invalid = df.where("_quality_status = 'invalid'").count()
            write_snapshot(
                df,
                table,
                city_id,
                snapshot_date,
                "_city",
                "_snapshot_date",
                merge_schema=True,
            )
            written = _slice_count(spark, table, city_id, snapshot_date)
            if written != rows:
                raise AssertionError(f"{dataset}: read {rows} rows, wrote {written}")
        except Exception as error:
            log.write(
                {
                    **entry,
                    "status": "failed",
                    "loaded_at_utc": datetime.now(UTC).isoformat(),
                    "error_message": " ".join(str(error).split())[:500],
                }
            )
            raise
        log.write(
            {
                **entry,
                "status": "success",
                "row_count": rows,
                "invalid_row_count": invalid,
                "loaded_at_utc": datetime.now(UTC).isoformat(),
            }
        )
        result[dataset] = "loaded"
        print(f"{dataset}: loaded {rows} rows ({invalid} flagged invalid)")
    return result
