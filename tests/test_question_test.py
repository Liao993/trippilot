"""The grading rules of the question test (F15.3). No model is called."""

from src.common.environment import repo_root
from src.semantic import question_test as qt

VIEW = qt.load_view(repo_root())


def choice(metrics, filters=(), group_by=()):
    return {
        "available": True,
        "metrics": list(metrics),
        "filters": [{"dimension": d, "op": o, "values": v} for d, o, v in filters],
        "group_by": list(group_by),
    }


def expected(metrics, filters=(), group_by=()):
    return choice(metrics, filters, group_by)


TORONTO = ("city_name", "=", ["Toronto"])
NIGHT = expected(["median_price_cad"], [TORONTO])


def test_the_21_questions_use_only_names_the_metric_view_has():
    questions = qt.load_questions(repo_root())
    assert len(questions) == 21
    for item in questions:
        assert not qt.invalid_parts(item["expected"], VIEW), item["question"]


def test_operator_and_case_do_not_matter():
    got = choice(["median_price_cad"], [("city_name", "in", ["toronto"])])
    assert qt.grade(NIGHT, got) == []


def test_wrong_metric_city_and_missing_filter_are_named():
    got = choice(["median_price_local"], [("city_name", "=", ["Ottawa"])])
    assert qt.grade(NIGHT, got) == ["metric", "filter"]
    assert qt.grade(NIGHT, choice(["median_price_cad"])) == ["filter"]


def test_listing_count_and_filters_that_change_nothing_are_allowed():
    got = choice(
        ["median_price_cad", "listing_count"],
        [TORONTO, ("has_short_stay_price", "=", [True])],
        ["city_name"],
    )
    assert qt.grade(NIGHT, got) == []


def test_a_filter_that_changes_a_count_is_not_allowed():
    want = expected(["listing_count"], [TORONTO])
    got = choice(["listing_count"], [TORONTO, ("has_short_stay_price", "=", [True])])
    assert qt.grade(want, got) == ["filter"]


def test_grouping_by_area_key_and_city_counts_as_by_neighbourhood():
    want = expected(["median_price_cad"], [TORONTO], ["neighbourhood"])
    got = choice(["median_price_cad"], [TORONTO], ["neighbourhood_key", "city_name"])
    assert qt.grade(want, got) == []
    assert qt.grade(want, choice(["median_price_cad"], [TORONTO])) == ["grouping"]


def test_not_available_must_match():
    no = {"available": False}
    assert qt.grade(no, no) == []
    assert qt.grade(no, NIGHT) == ["availability"]
    assert qt.grade(NIGHT, no) == ["availability"]


def test_unreadable_and_invented_answers_are_wrong():
    assert qt.grade(NIGHT, qt.parse_choice("I think Toronto")) == ["unreadable"]
    invented = choice(["cheapest_price"], [TORONTO])
    assert qt.invalid_parts(invented, VIEW) == ["cheapest_price"]


def test_parse_choice_reads_fenced_json_and_reasoning_blocks():
    assert qt.parse_choice('```json\n{"available": false}\n```') == {"available": False}
    blocks = [
        {"type": "reasoning", "summary": []},
        {"type": "text", "text": '{"available": false}'},
    ]
    assert qt.parse_choice(blocks) == {"available": False}


def test_prompt_carries_descriptions_synonyms_and_city_names():
    prompt = qt.system_prompt(VIEW, [("Toronto", "Canada")])
    assert "monthly_median_price_cad" in prompt
    assert "digital nomad price" in prompt
    assert "Toronto (Canada)" in prompt


def test_grouping_by_city_splits_an_answer_about_several_cities():
    canada = ("country_name", "=", ["Canada"])
    want = expected(["median_price_cad"], [canada])
    got = choice(["median_price_cad"], [canada], ["city_name"])
    assert qt.grade(want, got) == ["grouping"]
