"""Stops download: the city area, the queries, the saved file and the zip."""

import io
import json
import urllib.error
import zipfile

import pytest

from src.airbnb import city_files
from src.common.city_registry import load_city_registry
from src.common.environment import repo_root
from src.transport import stops


def node(name, lon, lat, **tags):
    return {"type": "node", "lon": lon, "lat": lat, "tags": {"name": name, **tags}}


AIRPORT = {
    "type": "way",
    "center": {"lon": -79.63, "lat": 43.68},
    "tags": {"aeroway": "aerodrome", "iata": "YYZ"},
}
UNION = node("Union Station", -79.38, 43.645, railway="station")


@pytest.fixture
def mac(tmp_path, monkeypatch):
    """A data folder with the neighbourhoods of Toronto, and a fake map service."""
    folder = tmp_path / "airbnb" / "toronto" / "2026-09-16"
    folder.mkdir(parents=True)
    ring = [[-79.5, 43.6], [-79.2, 43.6], [-79.2, 43.8], [-79.5, 43.6]]
    shape = {"geometry": {"type": "Polygon", "coordinates": [ring]}}
    (folder / "neighbourhoods.geojson").write_text(json.dumps({"features": [shape]}))
    queries = []

    def fake(query):
        queries.append(query)
        return [AIRPORT] if "aerodrome" in query else [UNION]

    monkeypatch.setattr(stops, "ask", fake)
    monkeypatch.setattr(stops, "transport_settings", lambda: {"toronto": SETTINGS})
    monkeypatch.setattr(stops.time, "sleep", lambda seconds: None)
    monkeypatch.setenv("TRIPPILOT_SOURCE_FILES", str(tmp_path / "airbnb"))
    return tmp_path, queries


SETTINGS = {"airports": ["YYZ"], "main_stations": ["Union Station", "Nowhere"]}


def test_a_city_is_downloaded_once_and_packed(mac, capsys):
    root, queries = mac

    stops.main(["toronto"])
    stops.main(["toronto"])

    assert len(queries) == 2  # the airports and the stops, only the first time
    (zipped,) = (root / "transport" / "inbox").glob("*.zip")
    assert zipped.name.startswith("toronto-") and zipped.name.endswith("-stops.zip")
    with zipfile.ZipFile(zipped) as archive:
        saved = json.loads(archive.read("stops.json"))
    assert saved["elements"] == [UNION] and saved["airports"] == [AIRPORT]
    # The box reaches the airport, which lies west of every neighbourhood.
    assert saved["boxes_south_west_north_east"][0][1] < -79.63
    out = capsys.readouterr().out
    assert "1 stops (station 1), airports YYZ" in out
    assert "main station not found: Nowhere" in out


def test_a_corrected_station_list_counts_without_a_new_download(
    mac, capsys, monkeypatch
):
    _, queries = mac
    stops.main(["toronto"])
    fixed = {"airports": ["YYZ", "YTZ"], "main_stations": ["union station"]}
    monkeypatch.setattr(stops, "transport_settings", lambda: {"toronto": fixed})
    capsys.readouterr()

    stops.main(["toronto"])

    out = capsys.readouterr().out
    assert len(queries) == 2
    assert "main station not found" not in out
    assert "has no airport YTZ" in out


def test_closed_and_planned_stations_and_funiculars_are_not_asked_for():
    for tag in ("disused", "abandoned", "proposed", "construction", "planned"):
        assert f'["{tag}"!="yes"]' in stops.STOPS
    assert '["station"!="funicular"]' in stops.STOPS


def test_the_airbnb_unpacking_skips_a_stops_zip(mac, tmp_path):
    root, _ = mac
    stops.main(["toronto"])

    city_files.unpack(root / "transport" / "inbox", tmp_path / "raw", "toronto")

    assert not (tmp_path / "raw").exists()


def test_a_missing_airport_saves_nothing(mac, monkeypatch):
    root, _ = mac
    monkeypatch.setattr(stops, "ask", lambda query: [])

    with pytest.raises(SystemExit, match="airport not found.*YYZ"):
        stops.main(["toronto"])

    assert not (root / "transport").exists()


def test_a_city_without_downloaded_areas_is_named(mac):
    root, _ = mac
    (root / "airbnb" / "toronto" / "2026-09-16" / "neighbourhoods.geojson").unlink()

    with pytest.raises(SystemExit, match="download the city files first"):
        stops.main(["toronto"])


def test_areas_on_both_sides_of_the_date_line_get_two_boxes():
    found = stops.boxes([(174.8, -41.3), (-176.5, -43.9)])

    assert len(found) == 2
    assert all(east - west < 1 for _, west, _, east in found)


def test_the_padding_is_two_kilometres():
    ((south, west, north, east),) = stops.boxes([(0.0, 0.0)])
    assert north == pytest.approx(0.018, abs=0.001) and west == -north
    assert south == -north and east == north


def answers(monkeypatch, *results):
    queue = list(results)

    def fake(request, timeout):
        assert request.get_header("User-agent") == stops.USER_AGENT
        result = queue.pop(0)
        if isinstance(result, int):
            raise urllib.error.HTTPError("u", result, "busy", None, None)
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr(stops.urllib.request, "urlopen", fake)
    monkeypatch.setattr(stops.time, "sleep", lambda seconds: None)
    return queue


def test_a_busy_server_is_asked_again(monkeypatch):
    answers(
        monkeypatch, 429, {"remark": "timed out", "elements": []}, {"elements": [1]}
    )
    assert stops.ask("q") == [1]


def test_an_incomplete_answer_is_never_accepted(monkeypatch):
    partial = {"remark": "timed out", "elements": [1]}
    answers(monkeypatch, partial, partial, partial)

    with pytest.raises(OSError, match="incomplete"):
        stops.ask("q")


def test_every_city_has_airports_and_a_station_list():
    cities = {c["city_id"] for c in load_city_registry(repo_root())["cities"]}
    settings = stops.transport_settings()

    assert set(settings) == cities
    for city_id, entry in settings.items():
        assert entry["airports"], city_id
        assert all(len(code) == 3 and code.isupper() for code in entry["airports"])
        assert isinstance(entry["main_stations"], list)
    assert set(stops.TEST_CITIES) <= cities
