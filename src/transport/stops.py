"""Download the stops of a city from OpenStreetMap and pack one zip per city.

Usage: python -m src.transport.stops <city_id ...|test|all>

It runs on the owner's computer. The area of a city comes from its downloaded
neighbourhoods.geojson, plus its airports (config/transport.yml), plus 2 km.
A city that is already downloaded is not asked for again: a landed file never
changes. Data © OpenStreetMap contributors, licence ODbL: it stays out of the
repo.
"""

import hashlib
import http.client
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import yaml

from src.airbnb.city_files import DEFAULT_FOLDER, INBOX, MANIFEST
from src.common.city_registry import load_city_registry
from src.common.environment import repo_root

# Listed on the OpenStreetMap wiki as free and without a rate limit. Another
# server: set TRIPPILOT_OVERPASS_URL.
SERVER = "https://overpass.private.coffee/api/interpreter"
# The service refuses scripts that don't say who they are. No name or email.
USER_AGENT = "TripPilot (https://github.com/Liao993/trippilot)"
TEST_CITIES = (
    "toronto",
    "london",
    "venice",
    "clark-county-nv",
    "nairobi",
    "tasmania",
)
PADDING_KM = 2.0
KM_PER_DEGREE = 111.32
PAUSE_SECONDS = 5
RETRY_SECONDS = (30, 90)
FILE = "stops.json"
CLOSED_TAGS = ("disused", "abandoned", "proposed", "construction", "planned")
STOPS = (
    'nwr["railway"~"^(station|halt|tram_stop)$"]'
    '["station"!="miniature"]["station"!="funicular"]'
    + "".join(f'["{tag}"!="yes"]' for tag in CLOSED_TAGS)
)
NAME_TAGS = ("name", "name:en", "official_name", "alt_name")


def transport_settings() -> dict[str, dict]:
    with (repo_root() / "config" / "transport.yml").open(encoding="utf-8") as file:
        return yaml.safe_load(file)["cities"]


def ask(query: str) -> list[dict]:
    """The elements of one Overpass query. A busy server is asked again."""
    request = urllib.request.Request(
        os.environ.get("TRIPPILOT_OVERPASS_URL", SERVER),
        data=urllib.parse.urlencode({"data": query}).encode(),
        headers={"User-Agent": USER_AGENT},
    )
    for wait in (*RETRY_SECONDS, None):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                answer = json.load(response)
            # A time-out still answers 200, with part of the data and a remark.
            if "remark" in answer:
                raise OSError(f"incomplete answer: {answer['remark']}")
            return answer["elements"]
        except urllib.error.HTTPError as error:
            if error.code not in (429, 502, 503, 504) or wait is None:
                raise
        except (OSError, ValueError, http.client.HTTPException):
            if wait is None:
                raise
        print(f"server busy, asking again in {wait} seconds")
        time.sleep(wait)
    raise AssertionError("unreachable")


def _points(coordinates):
    if coordinates and isinstance(coordinates[0], (int, float)):
        yield coordinates[0], coordinates[1]
    else:
        for item in coordinates:
            yield from _points(item)


def area_points(folder: Path, city_id: str) -> list[tuple[float, float]]:
    """(longitude, latitude) of the newest downloaded neighbourhood areas."""
    found = sorted((folder / city_id).glob("????-??-??/neighbourhoods.geojson"))
    if not found:
        raise ValueError(
            f"no neighbourhoods.geojson under {folder / city_id}: "
            "download the city files first"
        )
    shapes = json.loads(found[-1].read_text("utf-8"))
    return [
        point
        for feature in shapes["features"]
        if feature["geometry"]
        for point in _points(feature["geometry"]["coordinates"])
    ]


def position(element: dict) -> tuple[float, float]:
    """(longitude, latitude) of a node, or the middle of a way or relation."""
    place = element.get("center", element)
    return place["lon"], place["lat"]


def boxes(points: list[tuple[float, float]]) -> list[tuple[float, ...]]:
    """(south, west, north, east) around the points, plus the padding.

    Areas on both sides of the date line (New Zealand's Chatham Islands) get one
    box per side, or the box would circle the globe.
    """
    groups = [points]
    longitudes = [lon for lon, _ in points]
    if max(longitudes) - min(longitudes) > 180:
        groups = [
            [point for point in points if point[0] >= 0],
            [point for point in points if point[0] < 0],
        ]
    result = []
    for group in groups:
        lons, lats = zip(*group, strict=True)
        south, north = min(lats), max(lats)
        pad_lat = PADDING_KM / KM_PER_DEGREE
        pad_lon = pad_lat / math.cos(math.radians(max(abs(south), abs(north))))
        result.append(
            (
                round(max(south - pad_lat, -90), 5),
                round(max(min(lons) - pad_lon, -180), 5),
                round(min(north + pad_lat, 90), 5),
                round(min(max(lons) + pad_lon, 180), 5),
            )
        )
    return result


def _query(statements: list[str]) -> str:
    return f"[out:json][timeout:240];({''.join(statements)});out center;"


def find_airports(codes: list[str]) -> dict[str, list[dict]]:
    """The airports of every code, asked for in one request."""
    statements = [
        f'nwr["aeroway"="aerodrome"]["iata"="{code}"];' for code in sorted(set(codes))
    ]
    found: dict[str, list[dict]] = {}
    for element in ask(_query(statements)):
        found.setdefault(element["tags"]["iata"], []).append(element)
    return found


def missing_stations(names: list[str], elements: list[dict]) -> list[str]:
    known = {
        element.get("tags", {}).get(tag, "").casefold()
        for element in elements
        if element.get("tags", {}).get("railway") in ("station", "halt")
        for tag in NAME_TAGS
    }
    return [name for name in names if name.casefold() not in known]


def pack(folder: Path, city_id: str, day: str) -> Path:
    source = folder / city_id / day / FILE
    target = folder / INBOX / f"{city_id}-{day}-stops.zip"
    manifest = {
        "city": city_id,
        "date": day,
        "files": {FILE: hashlib.sha256(source.read_bytes()).hexdigest()},
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(manifest, indent=2))
        archive.write(source, FILE)
    partial.replace(target)
    return target


def downloaded(folder: Path, city_id: str) -> str | None:
    """The date of the stops already on disk, newest first."""
    found = sorted((folder / city_id).glob(f"????-??-??/{FILE}"))
    return found[-1].parent.name if found else None


def summary(city_id: str, content: dict, settings: dict) -> str:
    """One line per city, plus notes. The settings may be newer than the file."""
    kinds = Counter(e["tags"]["railway"] for e in content["elements"])
    counted = ", ".join(f"{kind} {count}" for kind, count in sorted(kinds.items()))
    stops = f"{len(content['elements'])} stops ({counted})" if kinds else "none found"
    airports = ", ".join(sorted({e["tags"]["iata"] for e in content["airports"]}))
    line = f"{city_id}: {stops}, airports {airports}"
    if absent := set(settings["airports"]) - set(airports.split(", ")):
        line += (
            f"\n{city_id}: NOTE: the saved file of {content['date']} has no airport "
            f"{', '.join(sorted(absent))}"
        )
    if missing := missing_stations(settings["main_stations"], content["elements"]):
        line += f"\n{city_id}: NOTE: main station not found: {', '.join(missing)}"
    return line


def download(
    folder: Path,
    airbnb_folder: Path,
    city_id: str,
    settings: dict,
    airports: dict[str, list[dict]],
) -> dict:
    """Ask for the stops of one city and save them once."""
    if missing := [code for code in settings["airports"] if code not in airports]:
        raise ValueError(f"airport not found on the map: {', '.join(missing)}")
    chosen = [e for code in settings["airports"] for e in airports[code]]
    area = boxes(area_points(airbnb_folder, city_id) + [position(e) for e in chosen])
    statements = [f"{STOPS}({','.join(map(str, box))});" for box in area]
    day = datetime.now(UTC).date().isoformat()
    content = {
        "city": city_id,
        "date": day,
        "attribution": "© OpenStreetMap contributors",
        "license": "ODbL 1.0",
        "boxes_south_west_north_east": area,
        "airports": chosen,
        "elements": ask(_query(statements)),
    }
    target = folder / city_id / day / FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    # Written aside first: a stopped run leaves no half file that looks done.
    partial = target.with_suffix(".part")
    partial.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    partial.replace(target)
    return content


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit("usage: stops.py <city ...|test|all>")
    settings = transport_settings()
    registry = [c["city_id"] for c in load_city_registry(repo_root())["cities"]]
    cities = {"all": registry, "test": list(TEST_CITIES)}.get(argv[0], argv)
    if unknown := [c for c in cities if c not in settings or c not in registry]:
        raise SystemExit(f"Refused: unknown city: {', '.join(unknown)}")
    airbnb = Path(os.environ.get("TRIPPILOT_SOURCE_FILES", DEFAULT_FOLDER)).expanduser()
    folder = airbnb.parent / "transport"

    todo = [city for city in cities if not downloaded(folder, city)]
    airports, refused = {}, []
    if todo:
        codes = [code for city in todo for code in settings[city]["airports"]]
        try:
            airports = find_airports(codes)
        except (OSError, ValueError, http.client.HTTPException) as error:
            raise SystemExit(
                f"Refused: the airports could not be read: {error}"
            ) from None

    for city_id in cities:
        try:
            day = downloaded(folder, city_id)
            if day:
                saved = folder / city_id / day / FILE
                content = json.loads(saved.read_text("utf-8"))
            else:
                time.sleep(PAUSE_SECONDS)
                content = download(folder, airbnb, city_id, settings[city_id], airports)
                day = content["date"]
            pack(folder, city_id, day)
            print(summary(city_id, content, settings[city_id]), flush=True)
        except (OSError, ValueError, KeyError, http.client.HTTPException) as error:
            refused.append(f"{city_id}: {error}")
            print(f"{city_id}: FAILED", flush=True)
    print(f"Zips to upload are in {folder / INBOX}")
    if refused:
        raise SystemExit("Failed, run the same command again:\n" + "\n".join(refused))


if __name__ == "__main__":
    main(sys.argv[1:])
