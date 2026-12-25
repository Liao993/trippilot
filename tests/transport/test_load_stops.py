"""Stops from a file to Silver rows, on invented data."""

import json

import pytest

from src import pipeline
from src.common.city_registry import (
    get_enabled_cities,
    get_stops_cities,
    load_city_registry,
)
from src.common.environment import repo_root
from src.transport import load_stops
from src.transport.stops import pack, transport_settings

SETTINGS = {
    "airports": ["YYZ", "YTZ"],
    "main_stations": ["Missing", "Union Station"],
}
CENTRE = (43.65, -79.38)


def node(osm_id, railway, name, lat=43.65, lon=-79.38, **tags):
    tags = {"railway": railway, **({"name": name} if name else {}), **tags}
    return {"type": "node", "id": osm_id, "lat": lat, "lon": lon, "tags": tags}


def airport(osm_id, code, lat=43.68, lon=-79.62):
    center = {"lat": lat, "lon": lon}
    tags = {"aeroway": "aerodrome", "iata": code}
    return {"type": "way", "id": osm_id, "center": center, "tags": tags}


AIRPORTS = [airport(1, "YTZ", 43.63, -79.40), airport(2, "YYZ")]


def clean(elements):
    rows = load_stops.bronze_rows({"elements": elements, "airports": AIRPORTS})
    accepted, rejected = load_stops.clean(rows, SETTINGS, CENTRE)
    assert len(accepted) + len(rejected) == len(rows)
    return {r["stop_key"]: r for r in accepted}, {
        r["stop_key"]: r["rejection_reason"] for r in rejected
    }


def test_the_same_stop_twice_is_one_row():
    stops, rejected = clean(
        [
            node(10, "station", " King  "),
            node(11, "station", "king", lat=43.6505),  # 55 m away
            node(12, "station", "King", lat=43.70),  # another place
            node(13, "tram_stop", "King"),  # another kind of stop
            node(14, "station", None),
            node(15, "station", None),
        ]
    )

    assert rejected == {"node/11": "DUPLICATE"}
    assert stops["node/10"]["stop_name"] == "King"
    assert {"node/12", "node/13", "node/14", "node/15"} <= set(stops)


def test_a_stop_without_a_position_and_a_tourist_train_are_rejected():
    lost = {"type": "node", "id": 20, "tags": {"railway": "station", "name": "Lost"}}
    stops, rejected = clean(
        [
            lost,
            node(21, "halt", "Heritage", usage="tourism"),
            node(22, "station", "Old", **{"railway:preserved": "yes"}),
        ]
    )

    assert rejected == {
        "node/20": "MISSING_POSITION",
        "node/21": "NOT_PUBLIC_TRANSPORT",
        "node/22": "NOT_PUBLIC_TRANSPORT",
    }
    assert set(stops) == {"way/1", "way/2"}


def test_the_first_listed_airport_and_station_are_the_main_ones():
    stops, _ = clean(
        [
            node(30, "tram_stop", "Union Station"),
            node(31, "station", "Union Station", lat=43.66),
            node(32, "station", "Union Station", lat=43.90),
        ]
    )

    assert [k for k, s in stops.items() if s["is_main_station"]] == ["node/31"]
    assert [s["iata_code"] for s in stops.values() if s["is_main_airport"]] == ["YYZ"]


def test_a_tram_stop_is_never_the_main_station():
    stops, _ = clean(
        [node(33, "tram_stop", "Missing"), node(34, "station", "Union Station")]
    )

    assert [k for k, s in stops.items() if s["is_main_station"]] == ["node/34"]


def test_a_name_only_a_duplicate_carries_still_finds_the_main_station():
    stops, _ = clean(
        [
            node(40, "station", "Union"),
            node(41, "station", "Union", alt_name="Union Station"),
        ]
    )

    assert stops["node/40"]["is_main_station"]


def test_an_uploaded_stops_zip_is_unpacked_for_its_city_only(tmp_path):
    source = tmp_path / "mac" / "toronto" / "2026-12-25" / "stops.json"
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps({"city": "toronto"}), encoding="utf-8")
    pack(tmp_path / "mac", "toronto", "2026-12-25")
    raw = tmp_path / "raw"

    for city in ("vancouver", "toronto"):
        load_stops.unpack(
            tmp_path / "mac" / "inbox",
            raw,
            city,
            expected={"stops.json"},
            suffix="-stops",
        )

    assert [p.relative_to(raw).as_posix() for p in raw.rglob("*.json")] == [
        "toronto/2026-12-25/stops.json"
    ]


def test_every_enabled_city_loads_stops_and_has_a_list():
    registry = load_city_registry(repo_root())

    assert get_stops_cities(registry) == get_enabled_cities(registry)
    assert set(get_stops_cities(registry)) <= set(transport_settings())


def test_a_bad_stops_file_fails_the_city_and_keeps_its_listings_ready(monkeypatch):
    ran, rows = [], {}

    class Log:
        def read(self, city, snapshot_date, dataset):
            return rows.get((city, snapshot_date, dataset))

        def write(self, row):
            rows[row["city"], row["snapshot_date"], row["dataset"]] = row

    def broken(spark, catalog, city_id, log, mode):
        ran.append(city_id)
        raise ValueError("broken on purpose")

    monkeypatch.setattr(pipeline, "newest_files", lambda c, city: ("2026-09-16", "h"))
    monkeypatch.setattr(pipeline, "transform", lambda *args: None)
    monkeypatch.setattr(pipeline, "load_stops", broken)

    pipeline.run_cities(None, "c", ["paris", "rome"], "new", Log(), {"rome"})

    assert ran == ["rome"]
    assert rows["rome", "2026-09-16", "ready"]["status"] == "success"
    assert rows["rome", "", "last_run"]["status"] == "failed"


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession

    session = SparkSession.builder.master("local[1]").getOrCreate()
    yield session
    session.stop()


def test_load_then_rerun(tmp_path, spark, monkeypatch, capsys):
    folder = tmp_path / "transit" / "toronto" / "2026-12-25"
    folder.mkdir(parents=True)
    content = {
        "city": "toronto",
        "elements": [
            node(1, "station", "Toronto Union Station"),
            node(2, "station", "Toronto Union Station"),
        ],
        "airports": [airport(3, "YYZ")],
    }
    (folder / "stops.json").write_text(json.dumps(content), encoding="utf-8")
    written, rows = {}, {}

    def keep_bronze(df, table, *args, **kwargs):
        written[table] = df.collect()

    def keep_silver(_spark, table, schema, city_id, found):
        written[table] = found

    class Log:
        def read(self, city, snapshot_date, dataset):
            return rows.get((city, snapshot_date, dataset))

        def write(self, row):
            rows[row["city"], row["snapshot_date"], row["dataset"]] = row

    monkeypatch.setattr(load_stops, "write_snapshot", keep_bronze)
    monkeypatch.setattr(load_stops, "_replace_city", keep_silver)
    log = Log()

    load_stops.load_stops(spark, "trippilot_test", "toronto", log, raw=str(tmp_path))
    load_stops.load_stops(spark, "trippilot_test", "toronto", log, raw=str(tmp_path))

    bronze = written["trippilot_test.bronze.osm_stops_bronze"]
    assert [r["_quality_status"] for r in bronze] == ["valid"] * 3
    assert {r["_source"] for r in bronze} == {"openstreetmap"}
    silver = written["trippilot_test.silver.osm_stops_silver"]
    assert [r["stop_type"] for r in silver] == ["airport", "station"]
    assert len(written["trippilot_test.silver.osm_stops_silver_rejected"]) == 1
    out = capsys.readouterr().out
    assert "toronto 2026-12-25: {'stops_bronze': 3, 'stops': 1" in out
    assert "stops: skipped" in out
    # The file's own row stays as older code wrote it, for a rollback.
    file_row = rows["toronto", "2026-12-25", "stops"]
    assert " " not in file_row["file_hash_sha256"]
    # A row from before the settings were kept loads the file once more.
    del rows["toronto", "2026-12-25", "stops_rules"]
    load_stops.load_stops(spark, "trippilot_test", "toronto", log, raw=str(tmp_path))
    assert "toronto 2026-12-25: {" in capsys.readouterr().out

    # A changed station list loads the same file again, without `all`.
    settings = transport_settings()
    settings["toronto"]["main_stations"] = ["Nowhere"]
    monkeypatch.setattr(load_stops, "transport_settings", lambda: settings)
    with pytest.raises(AssertionError, match="none of its main stations"):
        load_stops.load_stops(
            spark, "trippilot_test", "toronto", log, raw=str(tmp_path)
        )


def test_heritage_stops_named_in_the_settings_are_not_public_transport(monkeypatch):
    monkeypatch.setitem(SETTINGS, "not_public", ["Museum Halt", "node/41"])

    stops, rejected = clean(
        [
            node(40, "station", "Museum Halt"),
            node(41, "station", None),
            node(42, "station", "Union Station"),
        ]
    )

    assert rejected == {
        "node/40": "NOT_PUBLIC_TRANSPORT",
        "node/41": "NOT_PUBLIC_TRANSPORT",
    }
    assert "node/42" in stops


def test_a_city_without_public_rail_keeps_only_its_airports(monkeypatch):
    monkeypatch.setitem(SETTINGS, "public_rail", False)
    monkeypatch.setitem(SETTINGS, "main_stations", [])

    stops, rejected = clean([node(43, "station", "A"), node(44, "tram_stop", "B")])

    assert set(rejected) == {"node/43", "node/44"}
    assert set(stops) == {"way/1", "way/2"}
