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
)["required_columns"] + ["neighbourhood_cleansed", "last_scraped", "price_quote_raw"]


def write_city(
    folder,
    lat=49.28,
    lon=-123.12,
    scraped="2026-09-18",
    area="Riverside",
    names=",Riverside\n",
    quote="",
    extra=(),
):
    folder.mkdir(parents=True, exist_ok=True)
    text = io.StringIO()
    writer = csv.DictWriter(text, list(dict.fromkeys([*COLUMNS, *extra])), restval="")
    writer.writeheader()
    writer.writerow(
        {
            "id": "1",
            "neighbourhood_cleansed": area,
            "last_scraped": scraped,
            "price_quote_raw": quote,
        }
    )
    (folder / "listings.csv.gz").write_bytes(gzip.compress(text.getvalue().encode()))
    (folder / "neighbourhoods.csv").write_text(
        f"neighbourhood_group,neighbourhood\n{names}", encoding="utf-8"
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


def drop_shape(folder):
    """A second, good shape keeps the file readable while Riverside has none."""
    path = folder / "neighbourhoods.geojson"
    shapes = json.loads(path.read_text())
    good = shapes["features"][0]
    shapes["features"] = [
        {**good, "geometry": None},
        {**good, "properties": {"neighbourhood": 7, "neighbourhood_group": None}},
    ]
    path.write_text(json.dumps(shapes))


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

    assert target.parent == tmp_path / "inbox"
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
        (
            lambda f: write_city(f, names=",Riverside\n,riverside\n"),
            "twice: riverside",
        ),
        (lambda f: write_city(f, names=",Riverside\nNorth,\n"), "without a name"),
        (
            lambda f: write_city(f, names=",Riverside\n,Hilltop\n", area="Hilltop"),
            "no shape.*Hilltop",
        ),
        (lambda f: write_city(f, quote='{"currency": "USD"}'), "USD.*CAD"),
        (lambda f: write_city(f, extra=["brand_new"]), "not know: brand_new"),
        (lambda f: drop_shape(f), "no shape.*Riverside"),
    ],
)
def test_missing_damaged_and_wrong_files_are_refused(tmp_path, spoil, message):
    folder = tmp_path / "vancouver" / "2026-09-17"
    write_city(folder)
    spoil(folder)

    with pytest.raises(ValueError, match=f"(?i){message}"):
        city_files.pack(tmp_path, "vancouver")
    assert not list(tmp_path.rglob("*.zip"))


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


def page(tmp_path, city_path, *dates):
    links = "".join(
        f'<a href="https://data.insideairbnb.com/{city_path}/{date}/{part}">x</a>'
        for date in dates
        for part in (
            "data/listings.csv.gz",
            "visualisations/neighbourhoods.csv",
            "visualisations/neighbourhoods.geojson",
        )
    )
    (tmp_path / "Get the Data.html").write_text(links, encoding="utf-8")


def test_a_region_with_accents_is_found_and_printed_clickable(tmp_path):
    page(tmp_path, "japan/kant\u014d/tokyo", "2026-09-25")

    date, links = city_files.city_links(tmp_path, "tokyo")

    assert date == "2026-09-25"
    assert all("/japan/kant%C5%8D/tokyo/" in link for link in links)


@pytest.mark.parametrize(
    "dates, expected",
    [
        (("2026-09-14", "2026-12-15"), "2026-09-14"),
        (("2026-03-10", "2026-06-28"), "2026-06-28"),
        (("2026-06-01", "2026-10-02"), "2026-10-02"),
    ],
)
def test_the_quarter_is_preferred_then_the_closest_date(tmp_path, dates, expected):
    page(tmp_path, "canada/bc/vancouver", *dates)
    assert city_files.city_links(tmp_path, "vancouver", "2026-Q3")[0] == expected


def test_a_batch_holds_only_the_cities_not_yet_released():
    registry = {
        "cities": [
            {"city_id": "toronto", "batch": 1, "enabled": True},
            {"city_id": "london", "batch": 1, "enabled": False},
            {"city_id": "paris", "batch": 3, "enabled": False},
        ]
    }
    assert city_files.targets(registry, "batch-1") == ["london"]
    assert city_files.targets(registry, "paris") == ["paris"]
    with pytest.raises(ValueError, match="batch-2"):
        city_files.targets(registry, "batch-2")


def test_the_default_folder_is_the_ignored_data_folder():
    assert city_files.DEFAULT_FOLDER == repo_root() / "data" / "airbnb"
    assert "\n/data/\n" in (repo_root() / ".gitignore").read_text()


def test_a_batch_check_names_every_bad_city_and_zips_the_good(
    tmp_path, monkeypatch, capsys
):
    write_city(tmp_path / "vancouver" / "2026-09-17")
    monkeypatch.setattr(city_files, "targets", lambda r, t: ["london", "vancouver"])
    monkeypatch.setenv("TRIPPILOT_SOURCE_FILES", str(tmp_path))

    with pytest.raises(SystemExit, match="london"):
        city_files.main(["check", "batch-1"])

    assert (tmp_path / "inbox" / "vancouver-2026-09-17.zip").exists()
    assert "vancouver: 3 files OK" in capsys.readouterr().out


def test_blank_rows_and_a_missing_currency_are_reported_not_refused(tmp_path, capsys):
    write_city(tmp_path / "vancouver" / "2026-09-17", names=",Riverside\n,\n\n")

    city_files.pack(tmp_path, "vancouver")

    out = capsys.readouterr().out
    assert "2 blank rows in neighbourhoods.csv" in out
    assert "names no currency" in out


def test_one_name_in_two_groups_is_two_neighbourhoods(tmp_path):
    folder = tmp_path / "vancouver" / "2026-09-17"
    write_city(folder, names="West,Riverside\nEast,Riverside\n")
    shapes = json.loads((folder / "neighbourhoods.geojson").read_text())
    ring = shapes["features"][0]
    shapes["features"] = [
        {
            **ring,
            "properties": {"neighbourhood": "Riverside", "neighbourhood_group": group},
        }
        for group in ("West", "East")
    ]
    (folder / "neighbourhoods.geojson").write_text(json.dumps(shapes))

    assert city_files.pack(tmp_path, "vancouver").exists()


def test_links_of_a_country_without_region_folders_are_found(tmp_path):
    page(tmp_path, "new-zealand", "2026-09-03")
    assert city_files.city_links(tmp_path, "new-zealand")[0] == "2026-09-03"


def test_a_listed_name_without_area_or_listings_is_reported(tmp_path, capsys):
    folder = tmp_path / "vancouver" / "2026-09-17"
    write_city(folder, names=",Riverside\n,No usual address\n")

    assert city_files.pack(tmp_path, "vancouver").exists()

    out = capsys.readouterr().out
    assert "no listings and no area for No usual address" in out
