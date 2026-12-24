"""City files: links from the saved page, the file checks and the zip."""

import csv
import gzip
import io
import json
import zipfile

import pytest

from src.airbnb import city_files
from src.common.environment import repo_root
from src.quality.contract_loader import get_table_rules, load_contract

BASE = "https://data.insideairbnb.com/canada/bc/vancouver"
COLUMNS = get_table_rules(
    load_contract(repo_root() / "contracts/airbnb/bronze_listings.yml"),
    "bronze_listings",
)["required_columns"] + ["neighbourhood_cleansed", "last_scraped"]


def write_city(folder, lat=49.28, lon=-123.12, scraped="2026-09-18", area="Riverside"):
    folder.mkdir(parents=True, exist_ok=True)
    text = io.StringIO()
    writer = csv.DictWriter(text, list(dict.fromkeys(COLUMNS)), restval="")
    writer.writeheader()
    writer.writerow(
        {"id": "1", "neighbourhood_cleansed": area, "last_scraped": scraped}
    )
    (folder / "listings.csv.gz").write_bytes(gzip.compress(text.getvalue().encode()))
    (folder / "neighbourhoods.csv").write_text(
        "neighbourhood_group,neighbourhood\n,Riverside\n"
    )
    ring = [
        [lon - 0.1, lat - 0.1],
        [lon + 0.1, lat - 0.1],
        [lon + 0.1, lat + 0.1],
        [lon - 0.1, lat - 0.1],
    ]
    feature = {
        "type": "Feature",
        "properties": {"neighbourhood": "Riverside", "neighbourhood_group": None},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }
    (folder / "neighbourhoods.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": [feature]})
    )


def test_links_of_the_newest_date_come_from_the_saved_page(tmp_path):
    links = [
        f"{BASE}/{date}/{part}"
        for date in ("2026-06-01", "2026-09-17")
        for part in (
            "data/listings.csv.gz",
            "data/reviews.csv.gz",
            "visualisations/neighbourhoods.csv",
            "visualisations/neighbourhoods.geojson",
        )
    ]
    html = "".join(f'<a href="{link}">x</a>' for link in links)
    (tmp_path / "Get the Data.html").write_text(html)

    date, found = city_files.city_links(tmp_path, "vancouver")

    assert date == "2026-09-17"
    assert found == [
        f"{BASE}/2026-09-17/data/listings.csv.gz",
        f"{BASE}/2026-09-17/visualisations/neighbourhoods.csv",
        f"{BASE}/2026-09-17/visualisations/neighbourhoods.geojson",
    ]
    with pytest.raises(ValueError, match="no links"):
        city_files.city_links(tmp_path, "toronto")


def test_good_files_are_packed_with_their_hashes(tmp_path):
    write_city(tmp_path / "vancouver" / "2026-09-17")

    target = city_files.pack(tmp_path, "vancouver")

    with zipfile.ZipFile(target) as archive:
        assert sorted(archive.namelist()) == [
            "listings.csv.gz",
            "manifest.json",
            "neighbourhoods.csv",
            "neighbourhoods.geojson",
        ]
        assert json.loads(archive.read("manifest.json"))["date"] == "2026-09-17"


@pytest.mark.parametrize(
    "spoil, message",
    [
        (lambda f: (f / "neighbourhoods.csv").unlink(), "file not found"),
        (lambda f: (f / "listings.csv.gz").write_bytes(b"\x1f\x8bbroken"), "gzip"),
        (lambda f: write_city(f, lat=43.65, lon=-79.38), "another city"),
        (lambda f: write_city(f, scraped="2026-06-02"), "another date"),
        (lambda f: write_city(f, area="Elsewhere"), "neighbourhoods.csv"),
    ],
)
def test_missing_damaged_and_wrong_files_are_refused(tmp_path, spoil, message):
    folder = tmp_path / "vancouver" / "2026-09-17"
    write_city(folder)
    spoil(folder)

    with pytest.raises(ValueError, match=f"(?i){message}"):
        city_files.pack(tmp_path, "vancouver")
    assert not list(tmp_path.glob("*.zip"))


def test_the_job_unpacks_once_and_compares_hashes(tmp_path):
    write_city(tmp_path / "mac" / "vancouver" / "2026-09-17")
    target = city_files.pack(tmp_path / "mac", "vancouver")
    inbox, raw = tmp_path / "inbox", tmp_path / "raw"
    inbox.mkdir()
    (inbox / target.name).write_bytes(target.read_bytes())

    city_files.unpack(inbox, raw, "vancouver")
    city_files.unpack(inbox, raw, "vancouver")
    city_files.unpack(inbox, raw, "toronto")

    landed = raw / "vancouver" / "2026-09-17"
    assert sorted(path.name for path in landed.iterdir()) == [
        "listings.csv.gz",
        "neighbourhoods.csv",
        "neighbourhoods.geojson",
    ]
    (landed / "neighbourhoods.csv").write_text("changed")
    with pytest.raises(ValueError, match="different file"):
        city_files.unpack(inbox, raw, "vancouver")


def test_a_damaged_zip_member_lands_nothing(tmp_path):
    write_city(tmp_path / "mac" / "vancouver" / "2026-09-17")
    good = city_files.pack(tmp_path / "mac", "vancouver")
    inbox, raw = tmp_path / "inbox", tmp_path / "raw"
    inbox.mkdir()
    with (
        zipfile.ZipFile(good) as source,
        zipfile.ZipFile(inbox / good.name, "w") as bad,
    ):
        for name in source.namelist():
            data = source.read(name)
            bad.writestr(name, b"x" if name == "neighbourhoods.csv" else data)

    with pytest.raises(ValueError, match="hash"):
        city_files.unpack(inbox, raw, "vancouver")
    assert not raw.exists()
