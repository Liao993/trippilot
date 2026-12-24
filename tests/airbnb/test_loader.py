"""The one loader: snapshot folders, file checks, the load log rules and a run.

The run uses local Spark on invented files. The Delta write and the log table
are replaced by in-memory fakes.
"""

import gzip
import json

import pytest

from src.airbnb import loader

CATALOG = "trippilot_test"

LISTING_COLUMNS = [
    "id",
    "listing_url",
    "name",
    "host_id",
    "host_name",
    "neighbourhood_cleansed",
    "latitude",
    "longitude",
    "room_type",
    "price",
    "minimum_nights",
    "availability_365",
    "last_review",
]


def write_files(folder, listing_ids=("1", "")):
    folder.mkdir(parents=True, exist_ok=True)
    lines = [",".join(LISTING_COLUMNS)]
    lines += [i + "," * (len(LISTING_COLUMNS) - 1) for i in listing_ids]
    with gzip.open(folder / "listings.csv.gz", "wt", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")
    (folder / "neighbourhoods.csv").write_text(
        "neighbourhood_group,neighbourhood\n,Riverside\n", encoding="utf-8"
    )
    feature = {
        "type": "Feature",
        "properties": {"neighbourhood": "Riverside", "neighbourhood_group": None},
        "geometry": {"type": "Polygon", "coordinates": []},
    }
    (folder / "neighbourhoods.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": [feature]}),
        encoding="utf-8",
    )


def test_latest_snapshot_folder_wins(tmp_path):
    for name in ("2026-03-01", "2026-09-16", "notes"):
        (tmp_path / "toronto" / name).mkdir(parents=True)

    assert loader.find_snapshot(tmp_path, "toronto") == "2026-09-16"
    assert loader.find_snapshot(tmp_path, "toronto", "2026-03-01") == "2026-03-01"


@pytest.mark.parametrize("snapshot", [None, "2026-01-01", "../toronto"])
def test_missing_or_unsafe_snapshot_is_refused(tmp_path, snapshot):
    with pytest.raises(ValueError):
        loader.find_snapshot(tmp_path, "toronto", snapshot)


def test_load_decision():
    done = {"status": "success", "file_hash_sha256": "a"}

    assert loader.decide(None, "a") == "load"
    assert loader.decide({**done, "status": "failed"}, "b") == "load"
    assert loader.decide(done, "a") == "skip"
    with pytest.raises(ValueError, match="never changes"):
        loader.decide(done, "b")


@pytest.mark.parametrize(
    "name, content",
    [
        ("listings.csv.gz", b"not gzip"),
        ("neighbourhoods.csv", b"wrong,header\n"),
        ("neighbourhoods.geojson", b"{}"),
    ],
)
def test_a_damaged_file_is_refused(tmp_path, name, content):
    write_files(tmp_path)
    (tmp_path / name).write_bytes(content)

    with pytest.raises(ValueError):
        loader.check_files(tmp_path, loader.load_datasets())


def test_a_missing_file_is_refused(tmp_path):
    write_files(tmp_path)
    (tmp_path / "neighbourhoods.csv").unlink()

    with pytest.raises(ValueError, match="neighbourhoods.csv"):
        loader.check_files(tmp_path, loader.load_datasets())


class FakeLog:
    def __init__(self):
        self.rows = {}

    def read(self, city, snapshot_date, dataset):
        return self.rows.get((city, snapshot_date, dataset))

    def write(self, row):
        self.rows[(row["city"], row["snapshot_date"], row["dataset"])] = row


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession

    session = SparkSession.builder.master("local[1]").getOrCreate()
    yield session
    session.stop()


def test_load_then_rerun(tmp_path, spark, monkeypatch):
    write_files(tmp_path / "toronto" / "2026-09-16")
    written = {}

    def fake_write(df, table, *args, **kwargs):
        written[table] = df.collect()

    monkeypatch.setattr(loader, "write_snapshot", fake_write)
    monkeypatch.setattr(
        loader, "_slice_count", lambda _spark, table, *_: len(written.get(table, []))
    )
    log = FakeLog()

    first = loader.load_city(spark, "toronto", CATALOG, raw_root=tmp_path, log=log)
    second = loader.load_city(spark, "toronto", CATALOG, raw_root=tmp_path, log=log)

    assert first == {
        "listings": "loaded",
        "neighbourhoods": "loaded",
        "neighbourhood_geometry": "loaded",
    }
    assert set(second.values()) == {"skipped"}

    rows = written["trippilot_test.bronze.airbnb_listings_bronze"]
    # Silver needs both quality columns, also in an empty catalog.
    assert sorted(row["_quality_status"] for row in rows) == ["invalid", "valid"]
    assert rows[0]["_source_file_id"] == rows[0]["_file_hash_sha256"]
    entry = log.read("toronto", "2026-09-16", "listings")
    assert (entry["row_count"], entry["invalid_row_count"]) == (2, 1)


def test_a_failed_write_is_logged(tmp_path, spark, monkeypatch):
    write_files(tmp_path / "toronto" / "2026-09-16")

    def broken_write(*args, **kwargs):
        raise RuntimeError("quota")

    monkeypatch.setattr(loader, "write_snapshot", broken_write)
    log = FakeLog()

    with pytest.raises(RuntimeError):
        loader.load_city(spark, "toronto", CATALOG, raw_root=tmp_path, log=log)

    entry = log.read("toronto", "2026-09-16", "listings")
    assert entry["status"] == "failed"
    assert "quota" in entry["error_message"]


def test_unregistered_city_is_refused(tmp_path, spark):
    with pytest.raises(ValueError, match="registered"):
        loader.load_city(spark, "nowhere", CATALOG, raw_root=tmp_path, log=FakeLog())


def test_latest_loaded_slice():
    row = {"status": "success", "file_hash_sha256": "a", "snapshot_date": "2026-03-01"}
    newer = {**row, "snapshot_date": "2026-09-16", "file_hash_sha256": "b"}
    failed = {**row, "snapshot_date": "2026-12-01", "status": "failed"}

    assert loader.pick_latest([newer, row, failed]) == newer
    with pytest.raises(ValueError, match="run the loader"):
        loader.pick_latest([failed])
