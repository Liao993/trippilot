import csv
import gzip

from src.airbnb.make_sample import make_sample


def test_sample_is_fixed_and_has_one_broken_row(tmp_path):
    source, first, second = tmp_path / "in", tmp_path / "a", tmp_path / "b"
    source.mkdir()
    with gzip.open(source / "listings.csv.gz", "wt", encoding="utf-8") as file:
        file.write("id,name,room_type\n")
        file.writelines(f'{i},"two\nlines",Private room\n' for i in range(20))
    for name in ("neighbourhoods.csv", "neighbourhoods.geojson"):
        (source / name).write_text(name)

    make_sample(source, first, size=5)
    make_sample(source, second, size=5)

    with gzip.open(first / "listings.csv.gz", "rt", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 6
    assert rows[-1] == {"id": "999999999999", "name": "", "room_type": "Invented room"}
    assert (first / "listings.csv.gz").read_bytes() == (
        second / "listings.csv.gz"
    ).read_bytes()
    assert (first / "neighbourhoods.csv").read_text() == "neighbourhoods.csv"
