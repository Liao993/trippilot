"""Make the small test sample from the downloaded files of one snapshot.

Usage: python -m src.airbnb.make_sample <source folder> <output folder>

Both folders stay outside the repo. The same input always gives the same
sample: the listings with the smallest hash of their id, all neighbourhoods,
and one invented row that the rules must reject.
"""

import csv
import gzip
import hashlib
import io
import shutil
import sys
from pathlib import Path

BROKEN_ROW = {"id": "999999999999", "room_type": "Invented room"}


def make_sample(source: str | Path, target: str | Path, size: int = 500) -> None:
    source, target = Path(source), Path(target)
    target.mkdir(parents=True, exist_ok=True)
    csv.field_size_limit(sys.maxsize)
    with gzip.open(source / "listings.csv.gz", "rt", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = sorted(
            reader, key=lambda row: hashlib.sha256(row["id"].encode()).digest()
        )
    text = io.StringIO()
    writer = csv.DictWriter(text, reader.fieldnames, restval="")
    writer.writeheader()
    writer.writerows([*rows[:size], BROKEN_ROW])
    # mtime=0 keeps the file hash the same on every run.
    (target / "listings.csv.gz").write_bytes(
        gzip.compress(text.getvalue().encode("utf-8"), mtime=0)
    )
    for name in ("neighbourhoods.csv", "neighbourhoods.geojson"):
        shutil.copyfile(source / name, target / name)
    print(f"Sample: {min(size, len(rows))} listings and 1 invented row in {target}")


if __name__ == "__main__":
    make_sample(*sys.argv[1:])
