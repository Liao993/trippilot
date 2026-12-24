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


def test_unknown_step_is_refused():
    with pytest.raises(SystemExit):
        pipeline.main(["nope", "trippilot_test", "toronto"])
