"""The files of a new city: find the links, check the downloads, pack and unpack.

Usage: python -m src.airbnb.city_files <links|check> <city_id>

Nothing here contacts Inside Airbnb. The links are read from the "Get the Data"
page that the owner saved from the browser, and the owner clicks them. The
folder with the downloads stays outside the repo.
"""

import csv
import gzip
import hashlib
import json
import os
import re
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

from src.airbnb.loader import check_files, find_snapshot, load_datasets
from src.common.city_registry import get_city, load_city_registry
from src.common.environment import repo_root

DEFAULT_FOLDER = "~/Desktop/trippilot-source-files"
MANIFEST = "manifest.json"
# The publisher scrapes a city over a few days, starting on the snapshot date.
SCRAPE_DAYS = 7


def _city(city_id: str) -> dict:
    """A registered city. It may still be disabled: its files are checked first."""
    city = get_city(load_city_registry(repo_root()), city_id)
    if city is None:
        raise ValueError(f"city {city_id!r} is not in config/city_registry.yml")
    return city


def city_links(folder: str | Path, city_id: str) -> tuple[str, list[str]]:
    """The newest date of a city and its three links, from the saved page."""
    parts = [
        "data/listings.csv.gz",
        "visualisations/neighbourhoods.csv",
        "visualisations/neighbourhoods.geojson",
    ]
    pattern = re.compile(
        r"https?://data\.insideairbnb\.com/[a-z0-9/-]*?/"
        rf"{re.escape(city_id)}/(\d{{4}}-\d{{2}}-\d{{2}})/"
        rf"({'|'.join(map(re.escape, parts))})"
    )
    found: dict[str, dict[str, str]] = {}
    # A saved page is .html or Safari's .webarchive: both hold the links as text.
    for page in Path(folder).glob("*"):
        if page.suffix.lower() in (".html", ".htm", ".webarchive"):
            for match in pattern.finditer(page.read_bytes().decode("latin-1")):
                found.setdefault(match[1], {})[match[2]] = match[0]
    if not found:
        raise ValueError(f"{folder}: no links for {city_id} in a saved page")
    newest = max(found)
    missing = [part for part in parts if part not in found[newest]]
    if missing:
        raise ValueError(f"saved page has no link for {city_id} {newest}: {missing}")
    return newest, [found[newest][part] for part in parts]


def _points(coordinates):
    if coordinates and isinstance(coordinates[0], (int, float)):
        yield coordinates
    else:
        for item in coordinates:
            yield from _points(item)


def check_city_and_date(folder: Path, city: dict, snapshot_date: str) -> None:
    """Refuse files that open fine but belong to another city or date."""
    shapes = json.loads((folder / "neighbourhoods.geojson").read_text("utf-8"))
    points = [
        point
        for feature in shapes["features"]
        for point in _points(feature["geometry"]["coordinates"])
    ]
    longitudes, latitudes = zip(*(point[:2] for point in points), strict=True)
    if not (
        min(latitudes) <= city["latitude"] <= max(latitudes)
        and min(longitudes) <= city["longitude"] <= max(longitudes)
    ):
        raise ValueError(
            f"neighbourhoods.geojson does not cover {city['city_id']}: "
            "is it from another city?"
        )

    with (folder / "neighbourhoods.csv").open(encoding="utf-8", newline="") as file:
        names = {row["neighbourhood"] for row in csv.DictReader(file)}
    csv.field_size_limit(sys.maxsize)
    with gzip.open(
        folder / "listings.csv.gz", "rt", encoding="utf-8", newline=""
    ) as file:
        areas, scraped = set(), set()
        for row in csv.DictReader(file):
            areas.add(row["neighbourhood_cleansed"])
            scraped.add(row.get("last_scraped"))
    # A blank area is one bad row, which Silver rejects with a reason.
    if not areas - {""} <= names:
        raise ValueError(
            "listings.csv.gz has areas that neighbourhoods.csv does not list: "
            "are the files from one city?"
        )
    start = date.fromisoformat(snapshot_date)
    dates = [date.fromisoformat(day) for day in scraped if day]
    if not dates or not start <= min(dates) <= start + timedelta(days=SCRAPE_DAYS):
        raise ValueError(
            f"listings.csv.gz was not scraped from {snapshot_date} on: "
            "is it from another date?"
        )


def pack(folder: str | Path, city_id: str) -> Path:
    """Check the newest download of a city and pack it with its hashes."""
    city = _city(city_id)
    snapshot_date = find_snapshot(folder, city_id)
    source = Path(folder) / city_id / snapshot_date
    files = check_files(source, load_datasets())
    check_city_and_date(source, city, snapshot_date)

    manifest = {
        "city": city_id,
        "date": snapshot_date,
        "files": {Path(f["path"]).name: f["hash"] for f in files.values()},
    }
    target = Path(folder) / f"{city_id}-{snapshot_date}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(manifest, indent=2))
        for name in manifest["files"]:
            archive.write(source / name, name)
    return target


def unpack(inbox: str | Path, raw_root: str | Path, city_id: str) -> None:
    """Put each uploaded zip of a city into its raw folder. Safe to repeat.

    Only the file names of config/project.yml are read, so a zip cannot write
    anywhere else. Every hash is compared before the first file is written.
    """
    expected = {settings["file"] for settings in load_datasets().values()}
    pattern = re.compile(rf"{re.escape(city_id)}-(\d{{4}}-\d{{2}}-\d{{2}})\.zip")
    for path in sorted(Path(inbox).glob("*.zip")):
        match = pattern.fullmatch(path.name)
        if not match:
            continue
        target = Path(raw_root) / city_id / match[1]
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read(MANIFEST))
            hashes = manifest["files"]
            if (manifest["city"], manifest["date"]) != (city_id, match[1]):
                raise ValueError(
                    f"{path.name}: the zip name does not match its content"
                )
            if set(hashes) != expected:
                raise ValueError(f"{path.name}: expected the files {sorted(expected)}")
            content = {name: archive.read(name) for name in sorted(expected)}
        for name, data in content.items():
            if hashlib.sha256(data).hexdigest() != hashes[name]:
                raise ValueError(f"{path.name}: hash of {name} does not match")
            existing = target / name
            if existing.exists() and existing.read_bytes() != data:
                raise ValueError(
                    f"{existing}: a different file is already there. A landed file "
                    "never changes"
                )
        target.mkdir(parents=True, exist_ok=True)
        for name, data in content.items():
            if not (target / name).exists():
                (target / name).write_bytes(data)
        print(f"{path.name}: unpacked")


def main(argv: list[str]) -> None:
    if len(argv) != 2 or argv[0] not in ("links", "check"):
        raise SystemExit("usage: city_files.py <links|check> <city_id>")
    command, city_id = argv
    folder = Path(os.environ.get("TRIPPILOT_SOURCE_FILES", DEFAULT_FOLDER)).expanduser()
    try:
        _city(city_id)
        if command == "links":
            snapshot_date, links = city_links(folder, city_id)
            target = folder / city_id / snapshot_date
            target.mkdir(parents=True, exist_ok=True)
            print(f"Save these three files into {target}:")
            print("\n".join(links))
        else:
            target = pack(folder, city_id)
            print(f"3 files OK. Upload this zip: {target}")
    except (ValueError, OSError) as error:
        raise SystemExit(f"Refused: {error}") from None


if __name__ == "__main__":
    main(sys.argv[1:])
