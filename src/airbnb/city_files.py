"""The files of a new city: find the links, check the downloads, pack and unpack.

Usage: python -m src.airbnb.city_files <links|check> <city_id|batch-N> [quarter]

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
from urllib.parse import quote

import yaml

from src.airbnb.listings_silver import DETAILED_LISTINGS_SOURCE_COLUMNS
from src.airbnb.loader import check_files, find_snapshot, load_datasets
from src.common.city_registry import get_city, load_city_registry
from src.common.environment import repo_root

DEFAULT_FOLDER = repo_root() / "data" / "airbnb"
MANIFEST = "manifest.json"
# The publisher scrapes a city over a few days, starting on the snapshot date.
SCRAPE_DAYS = 7
INBOX = "inbox"
# The same pattern as the quality table (stg_silver__listings).
CURRENCY = re.compile(r'"currency": *"([A-Z]{3})"')


def _city(city_id: str) -> dict:
    """A registered city. It may still be disabled: its files are checked first."""
    city = get_city(load_city_registry(repo_root()), city_id)
    if city is None:
        raise ValueError(f"city {city_id!r} is not in config/city_registry.yml")
    return city


def chosen_quarter() -> str:
    """The quarter all cities should come from, for example 2026-Q3."""
    with (repo_root() / "config" / "project.yml").open() as file:
        return yaml.safe_load(file)["sources"]["airbnb"]["quarter"]


def pick_date(dates, quarter: str) -> str:
    """The newest date in the quarter, else the date closest to it."""
    match = re.fullmatch(r"(\d{4})-Q([1-4])", quarter)
    if not match:
        raise ValueError(f"quarter must look like 2026-Q3, got {quarter!r}")
    year, number = int(match[1]), int(match[2])
    start = date(year, 3 * number - 2, 1)
    end = date(year + number // 4, 3 * number % 12 + 1, 1) - timedelta(days=1)

    def rank(day: str) -> tuple[int, int]:
        value = date.fromisoformat(day)
        return max((start - value).days, (value - end).days, 0), -value.toordinal()

    return min(dates, key=rank)


def _in_quarter(day: str, quarter: str) -> bool:
    month = date.fromisoformat(day).month
    return quarter == f"{day[:4]}-Q{(month - 1) // 3 + 1}"


def targets(registry: dict, target: str) -> list[str]:
    """One city, or the cities of a batch that are not released (enabled) yet."""
    batch = re.fullmatch(r"batch-(\d)", target)
    if not batch:
        return [target]
    found = [
        city["city_id"]
        for city in registry["cities"]
        if city.get("batch") == int(batch[1]) and not city["enabled"]
    ]
    if not found:
        raise ValueError(f"{target}: no city left to load")
    return found


def city_links(
    folder: str | Path, city_id: str, quarter: str | None = None
) -> tuple[str, list[str]]:
    """The date of a city in the quarter and its three links, from the saved page."""
    parts = [
        "data/listings.csv.gz",
        "visualisations/neighbourhoods.csv",
        "visualisations/neighbourhoods.geojson",
    ]
    pattern = re.compile(
        r"""https?://data\.insideairbnb\.com/(?:[^\s"'<>]*?/)?"""
        rf"{re.escape(city_id)}/(\d{{4}}-\d{{2}}-\d{{2}})/"
        rf"({'|'.join(map(re.escape, parts))})"
    )
    found: dict[str, dict[str, str]] = {}
    # A saved page is .html or Safari's .webarchive: both hold the links as text.
    for page in Path(folder).glob("*"):
        if page.suffix.lower() in (".html", ".htm", ".webarchive"):
            for match in pattern.finditer(page.read_bytes().decode("utf-8", "replace")):
                found.setdefault(match[1], {})[match[2]] = match[0]
    if not found:
        raise ValueError(f"{folder}: no links for {city_id} in a saved page")
    picked = pick_date(found, quarter or chosen_quarter())
    missing = [part for part in parts if part not in found[picked]]
    if missing:
        raise ValueError(f"saved page has no link for {city_id} {picked}: {missing}")
    # Encoded, so a terminal keeps the whole link clickable.
    return picked, [quote(found[picked][part], safe=":/%") for part in parts]


def _points(coordinates):
    if coordinates and isinstance(coordinates[0], (int, float)):
        yield coordinates
    else:
        for item in coordinates:
            yield from _points(item)


def _pair(group: str | None, name: str | None) -> tuple[str, str]:
    """A neighbourhood is (group, name), see ADR-017."""
    return str(group or "").strip(), str(name or "").strip()


def check_neighbourhoods(folder: Path, features: list) -> tuple[set[str], set[str]]:
    """Refuse a list the release would fail on. Returns (listed, without area)."""
    with (folder / "neighbourhoods.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    header, rows = rows[0], rows[1:]
    shapes = {
        _pair(
            feature["properties"].get("neighbourhood_group"),
            feature["properties"].get("neighbourhood"),
        )
        for feature in features
        if feature["geometry"]
    }
    blank, unnamed, seen, twice, unshaped, names = 0, 0, set(), [], [], set()
    for row in rows:
        record = dict(zip(header, row, strict=False))
        names.add(record.get("neighbourhood"))
        group, name = _pair(
            record.get("neighbourhood_group"), record.get("neighbourhood")
        )
        if not group and not name:
            blank += 1
            continue
        if not name:
            unnamed += 1
            continue
        key = group.lower(), name.lower()
        if key in seen:
            twice.append(name)
        elif (group, name) not in shapes:
            unshaped.append(name)
        seen.add(key)
    problems = []
    if unnamed:
        problems.append(f"{unnamed} rows with a group but without a name")
    if twice:
        problems.append(f"the same name twice: {', '.join(sorted(set(twice)))}")
    if problems:
        raise ValueError("neighbourhoods.csv: " + "; ".join(problems))
    if blank:
        print(
            f"{folder.parent.name}: NOTE: {blank} blank rows in neighbourhoods.csv, "
            "the release ignores them"
        )
    return names, set(unshaped)


def check_city_and_date(folder: Path, city: dict, snapshot_date: str) -> None:
    """Refuse files the release would fail on, or of another city or date."""
    shapes = json.loads((folder / "neighbourhoods.geojson").read_text("utf-8"))
    points = [
        point
        for feature in shapes["features"]
        if feature["geometry"]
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

    names, unshaped = check_neighbourhoods(folder, shapes["features"])
    csv.field_size_limit(sys.maxsize)
    with gzip.open(
        folder / "listings.csv.gz", "rt", encoding="utf-8", newline=""
    ) as file:
        areas, scraped, currencies = set(), set(), set()
        reader = csv.DictReader(file)
        # Bronze keeps one table for all cities, and Silver refuses a new column.
        if new := set(reader.fieldnames or ()) - set(DETAILED_LISTINGS_SOURCE_COLUMNS):
            raise ValueError(
                f"listings.csv.gz has columns the release does not know: "
                f"{', '.join(sorted(new))}"
            )
        for row in reader:
            areas.add(row["neighbourhood_cleansed"])
            scraped.add(row.get("last_scraped"))
            currencies.update(CURRENCY.findall(row.get("price_quote_raw") or ""))
    # An area without a shape only matters when listings are in it (ADR-019).
    if used := unshaped & {(area or "").strip() for area in areas}:
        raise ValueError(
            "listings.csv.gz has listings in areas with no shape in "
            f"neighbourhoods.geojson: {', '.join(sorted(used))}"
        )
    if unshaped:
        print(
            f"{city['city_id']}: NOTE: no listings and no area for "
            f"{', '.join(sorted(unshaped))}, the release ignores them"
        )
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
    if others := currencies - {city["currency"]}:
        raise ValueError(
            f"listings.csv.gz has prices in {', '.join(sorted(others))}, but the "
            f"settings say {city['currency']}"
        )
    if not currencies:
        print(
            f"{city['city_id']}: NOTE: listings.csv.gz names no currency, "
            f"the settings say {city['currency']}"
        )


def pack(folder: str | Path, city_id: str, quarter: str | None = None) -> Path:
    """Check the download of a city for the quarter and pack it with its hashes."""
    city = _city(city_id)
    dates = [
        path.name
        for path in (Path(folder) / city_id).glob("*")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.name)
    ]
    wanted = pick_date(dates, quarter or chosen_quarter()) if dates else None
    snapshot_date = find_snapshot(folder, city_id, wanted)
    source = Path(folder) / city_id / snapshot_date
    files = check_files(source, load_datasets())
    check_city_and_date(source, city, snapshot_date)

    manifest = {
        "city": city_id,
        "date": snapshot_date,
        "files": {Path(f["path"]).name: f["hash"] for f in files.values()},
    }
    target = Path(folder) / INBOX / f"{city_id}-{snapshot_date}.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(manifest, indent=2))
        for name in manifest["files"]:
            archive.write(source / name, name)
    return target


def unpack(
    inbox: str | Path,
    raw_root: str | Path,
    city_id: str,
    expected: set[str] | None = None,
    suffix: str = "",
) -> None:
    """Put each uploaded zip of a city into its raw folder. Safe to repeat.

    The stops zips (`-stops`) name their own expected file.

    Only the file names of config/project.yml are read, so a zip cannot write
    anywhere else. Every hash is compared before the first file is written.
    """
    expected = expected or {s["file"] for s in load_datasets().values()}
    pattern = re.compile(
        rf"{re.escape(city_id)}-(\d{{4}}-\d{{2}}-\d{{2}}){suffix}\.zip"
    )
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


def show_links(folder: Path, city_id: str, quarter: str) -> None:
    """Make the date folder of a city and print what to save into it."""
    files = [settings["file"] for settings in load_datasets().values()]
    for existing in (folder / city_id).glob("????-??-??"):
        if _in_quarter(existing.name, quarter) and all(
            (existing / name).exists() for name in files
        ):
            print(f"{city_id}: already downloaded in {existing}")
            return
    snapshot_date, links = city_links(folder, city_id, quarter)
    target = folder / city_id / snapshot_date
    target.mkdir(parents=True, exist_ok=True)
    print(f"Save these three files into {target}:")
    if not _in_quarter(snapshot_date, quarter):
        print(f"NOTE: {city_id} has no {quarter} data, this is the closest date.")
    print("\n".join(links))


def main(argv: list[str]) -> None:
    if len(argv) not in (2, 3) or argv[0] not in ("links", "check"):
        raise SystemExit("usage: city_files.py <links|check> <city|batch-N> [quarter]")
    command, target = argv[:2]
    folder = Path(os.environ.get("TRIPPILOT_SOURCE_FILES", DEFAULT_FOLDER)).expanduser()
    try:
        quarter = argv[2] if len(argv) == 3 and argv[2] else chosen_quarter()
        cities = targets(load_city_registry(repo_root()), target)
    except ValueError as error:
        raise SystemExit(f"Refused: {error}") from None
    refused = []
    for city_id in cities:
        try:
            _city(city_id)
            if command == "links":
                show_links(folder, city_id, quarter)
            else:
                packed = pack(folder, city_id, quarter)
                print(f"{city_id}: 3 files OK. Upload this zip: {packed}")
        except (ValueError, OSError) as error:
            refused.append(f"{city_id}: {error}")
    if refused:
        raise SystemExit("Refused:\n" + "\n".join(refused))


if __name__ == "__main__":
    main(sys.argv[1:])
