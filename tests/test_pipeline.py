import pytest

from src import pipeline

COUNTS = {
    "bronze": 501,
    "accepted": 500,
    "rejected": 1,
    "location_check": 500,
    "gold_listings": 500,
    "gold_listing_ids": 500,
    "listed_neighbourhoods": 140,
    "neighbourhoods": 140,
    "gold_neighbourhoods": 140,
}


def test_matching_counts_pass():
    assert pipeline.find_count_problems(COUNTS) == []


@pytest.mark.parametrize(
    "name, value",
    [
        ("rejected", 0),
        ("location_check", 499),
        ("gold_listings", 1000),
        ("gold_listing_ids", 499),
        ("gold_neighbourhoods", 0),
        ("listed_neighbourhoods", 141),
        ("accepted", 0),
    ],
)
def test_a_wrong_count_is_reported(name, value):
    assert pipeline.find_count_problems({**COUNTS, name: value})


def test_silver_counts_are_checked_before_gold_exists():
    silver = {k: v for k, v in COUNTS.items() if not k.startswith("gold")}
    assert pipeline.find_silver_problems(silver) == []
    assert pipeline.find_silver_problems({**silver, "rejected": 0})


class FakeLog:
    def __init__(self):
        self.entries = {}

    def read(self, city, snapshot_date, dataset):
        return self.entries.get((city, snapshot_date, dataset))

    def write(self, row):
        self.entries[row["city"], row["snapshot_date"], row["dataset"]] = row

    def status(self, city, dataset, snapshot_date=""):
        return self.entries[city, snapshot_date, dataset]["status"]


@pytest.fixture
def steps(monkeypatch):
    """Invented cities: what ran, and which of them fail."""
    ran, broken = [], set()

    def transform(spark, catalog, city_id):
        ran.append(city_id)
        if city_id in broken:
            raise ValueError("broken on purpose")

    monkeypatch.setattr(pipeline, "newest_files", lambda c, city: ("2026-09-16", "h1"))
    monkeypatch.setattr(pipeline, "transform", transform)
    return ran, broken


def test_a_failed_city_does_not_stop_the_others(steps, capsys):
    ran, broken = steps
    broken.add("paris")
    log = FakeLog()

    pipeline.run_cities(None, "c", ["paris", "rome"], "new", log)

    assert ran == ["paris", "rome"]
    assert log.status("rome", "ready", "2026-09-16") == "success"
    assert log.status("paris", "ready", "2026-09-16") != "success"
    assert log.status("paris", "last_run") == "failed"
    assert "FAILED: paris" in capsys.readouterr().out


def test_only_new_files_run_unless_all_is_asked(steps):
    ran, _ = steps
    log = FakeLog()
    pipeline.run_cities(None, "c", ["rome"], "new", log)
    pipeline.run_cities(None, "c", ["rome"], "new", log)
    assert ran == ["rome"]
    assert log.status("rome", "last_run") == "success"

    pipeline.run_cities(None, "c", ["rome"], "all", log)
    assert ran == ["rome", "rome"]


def test_a_rerun_that_fails_takes_the_city_out_of_gold(steps):
    _, broken = steps
    log = FakeLog()
    pipeline.run_cities(None, "c", ["rome"], "new", log)
    broken.add("rome")
    pipeline.run_cities(None, "c", ["rome"], "all", log)
    assert log.status("rome", "ready", "2026-09-16") != "success"


def test_check_names_every_failed_city(monkeypatch):
    log = FakeLog()
    for city, status in [("oslo", "success"), ("paris", "failed")]:
        log.write(pipeline.log_row(city, "", "last_run", status))

    def count_check(spark, catalog, city_id):
        raise AssertionError("counts differ")

    monkeypatch.setattr(pipeline, "check_city", count_check)
    with pytest.raises(AssertionError, match="FAILED: oslo, paris, rome"):
        pipeline.check_cities(None, "c", ["oslo", "paris", "rome"], log)


@pytest.mark.parametrize(
    "argv",
    [["nope", "trippilot_test"], ["silver", "trippilot_test", "toronto"]],
)
def test_unknown_step_or_mode_is_refused(argv):
    with pytest.raises(SystemExit):
        pipeline.main(argv)


def test_a_listed_name_without_area_or_listings_is_not_expected_in_silver():
    from pyspark.sql import SparkSession

    spark = SparkSession.builder.master("local[1]").getOrCreate()
    key = "_city string, _snapshot_date string, neighbourhood_group string"

    def view(name, columns, rows):
        spark.createDataFrame(
            [("hobart", "2026-09-01", *row) for row in rows], f"{key}, {columns}"
        ).createOrReplaceTempView(name)

    names = [
        (None, "Glebe"),  # has an area
        (None, "No usual address"),  # neither area nor listing: not expected
        (None, "Lost"),  # listings but no area: expected, so the city fails
        (None, "Empty"),  # an area without geometry, and no listing
        ("North", None),  # a group without a name stays expected
        (None, None),  # blank line
    ]
    view("names", "neighbourhood string", names)
    view(
        "shapes",
        "neighbourhood string, geometry_json string",
        [(None, "Glebe", "{}"), (None, "Empty", None)],
    )
    view("listings", "neighbourhood_cleansed string", [(None, "Lost")])

    found = pipeline.listed_neighbourhoods(
        spark, "names", "shapes", "listings", "hobart", "2026-09-01"
    )

    assert found == 3
