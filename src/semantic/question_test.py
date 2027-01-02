"""Does a model pick the right metric, filters and grouping? (F15.3)

The model sees the descriptions of the metric view, read from the dbt model, and
one question at a time. It only chooses from that list and writes no SQL.

Usage: ``just question-test`` or, for new questions,
``just question-test path/to/questions.yml``.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from src.common.city_registry import load_city_registry
from src.common.environment import repo_root

MODEL = "databricks-gpt-oss-120b"
OPERATORS = ("=", "in", "<", "<=", ">", ">=")
SHORT_PRICE_METRICS = {
    "median_price_cad",
    "median_price_local",
    "low_price_cad",
    "high_price_cad",
}

INSTRUCTIONS = """You turn one question about places to stay into a choice from the
list below. You do not answer the question and you write no SQL.

Reply with one JSON object and nothing else:
{"available": true, "metrics": ["..."],
 "filters": [{"dimension": "...", "op": "...", "values": ["..."]}],
 "group_by": ["..."]}
or, when the data cannot answer the question:
{"available": false, "reason": "..."}

Use only the metric and dimension names below. "op" is one of =, in, <, <=, >, >=.
Booleans are true or false and numbers are numbers. Filter only on what the
question asks for. Group by a dimension when the answer compares or ranks it."""


def load_view(root: Path) -> dict[str, Any]:
    """The metric view of the dbt model, without its Jinja."""
    text = (root / "dbt/models/gold/listing_metrics.sql").read_text()
    body = text.split("\n", 1)[1]  # the first line is the dbt config
    return yaml.safe_load(re.sub(r"\{\{.*?\}\}", "ref", body))


def load_questions(root: Path, path: str | None = None) -> list[dict[str, Any]]:
    file = Path(path) if path else root / "src/semantic/questions.yml"
    return yaml.safe_load(file.read_text())["questions"]


def system_prompt(view: dict[str, Any], cities: list[tuple[str, str]]) -> str:
    def lines(items: list[dict[str, Any]]) -> str:
        return "\n".join(
            f"- {item['name']}: {item['comment']}"
            f" Also called: {', '.join(item.get('synonyms', []))}."
            for item in items
        )

    names = "; ".join(f"{city} ({country})" for city, country in cities)
    return (
        f"{INSTRUCTIONS}\n\nAbout the data: {view['comment']}\n\n"
        f"Metrics:\n{lines(view['measures'])}\n\n"
        f"Dimensions (for filters and grouping):\n{lines(view['dimensions'])}\n\n"
        f"Cities: {names}"
    )


def parse_choice(content: Any) -> dict[str, Any] | None:
    """The JSON object in a model reply, or None when there is none."""
    if isinstance(content, list):  # reasoning models reply in typed blocks
        content = "".join(
            block.get("text", "") for block in content if block.get("type") == "text"
        )
    found = re.search(r"\{.*\}", content or "", re.DOTALL)
    try:
        choice = json.loads(found.group()) if found else None
    except json.JSONDecodeError:
        return None
    return choice if isinstance(choice, dict) else None


def invalid_parts(choice: dict[str, Any], view: dict[str, Any]) -> list[str]:
    """Names and operators that are not on the list."""
    metrics = {m["name"] for m in view["measures"]}
    dimensions = {d["name"] for d in view["dimensions"]}
    filters = choice.get("filters") or []
    return (
        [m for m in choice.get("metrics") or [] if m not in metrics]
        + [f["dimension"] for f in filters if f["dimension"] not in dimensions]
        + [f["op"] for f in filters if f["op"] not in OPERATORS]
        + [g for g in choice.get("group_by") or [] if g not in dimensions]
    )


def _filters(choice: dict[str, Any]) -> set[tuple]:
    found = set()
    for item in choice.get("filters") or []:
        values = item["values"]
        values = values if isinstance(values, list) else [values]
        op = "in" if item["op"] == "=" else item["op"]
        found.add((item["dimension"], op, frozenset(str(v).casefold() for v in values)))
    return found


def _harmless_filters(metrics: set[str]) -> set[tuple]:
    """Filters a metric already applies itself, so adding them changes nothing."""
    if metrics <= SHORT_PRICE_METRICS:
        return {
            ("has_short_stay_price", "in", frozenset({"true"})),
            ("stay_length", "in", frozenset({"short"})),
        }
    if metrics == {"monthly_median_price_cad"}:
        return {("stay_length", "in", frozenset({"monthly"}))}
    return set()


def _grouping(choice: dict[str, Any]) -> set[str]:
    # The area key groups the same areas as the area name.
    return {
        "neighbourhood" if g == "neighbourhood_key" else g
        for g in choice.get("group_by") or []
    }


def grade(expected: dict[str, Any], got: dict[str, Any] | None) -> list[str]:
    """What is wrong with a choice; an empty list means right."""
    try:
        if got is None:
            return ["unreadable"]
        if got.get("available") is not expected["available"]:
            return ["availability"]
        if not expected["available"]:
            return []
        wrong = []
        want = set(expected["metrics"])
        # The view asks to show listing_count beside every answer.
        metrics = set(got.get("metrics") or [])
        if metrics - want == {"listing_count"}:
            metrics = want & metrics
        if metrics != want:
            wrong.append("metric")
        filters, needed = _filters(got), _filters(expected)
        if not needed <= filters or filters - needed - _harmless_filters(want):
            wrong.append("filter")
        # One row per city or currency changes no number of a one-city answer.
        one_city = any(d == "city_name" and len(values) == 1 for d, _, values in needed)
        extra = {"city_name"} if one_city else set()
        # A neighbourhood name repeats between cities, so the view asks for both.
        if "neighbourhood" in _grouping(expected):
            extra.add("city_name")
        if want == {"median_price_local"}:
            extra.add("currency")
        groups, needed_groups = _grouping(got), _grouping(expected)
        if not needed_groups <= groups or groups - needed_groups - extra:
            wrong.append("grouping")
        return wrong
    except (KeyError, TypeError, AttributeError):  # not the asked shape
        return ["unreadable"]


def main(args: list[str]) -> None:
    # Installed with dbt-databricks (requirements-dbt.txt).
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.core import Config
    from databricks.sdk.service.serving import ChatMessage, ChatMessageRole

    root = repo_root()
    view = load_view(root)
    registry = load_city_registry(root)
    prompt = system_prompt(
        view, [(c["display_name"], c["country_name"]) for c in registry["cities"]]
    )
    profile = os.environ.get("DATABRICKS_CONFIG_PROFILE")
    if not profile and not os.environ.get("DATABRICKS_HOST"):
        profile = "trippilot-dev"
    # A reasoning model can need more than the default 60 seconds.
    client = WorkspaceClient(config=Config(profile=profile, http_timeout_seconds=300))

    questions = load_questions(root, args[0] if args else None)
    right = tokens = 0
    for number, item in enumerate(questions, 1):
        reply = client.serving_endpoints.query(
            name=MODEL,
            messages=[
                ChatMessage(role=ChatMessageRole.SYSTEM, content=prompt),
                ChatMessage(role=ChatMessageRole.USER, content=item["question"]),
            ],
            max_tokens=2000,
            temperature=0.0,
        )
        tokens += reply.usage.total_tokens
        got = parse_choice(reply.choices[0].message.content)
        wrong = grade(item["expected"], got)
        right += not wrong
        print(f"{number:>2} {'ok' if not wrong else ','.join(wrong)}")
        if wrong:
            print(f"   {item['question']}\n   got {json.dumps(got)}")
    print(f"Score: {right} of {len(questions)}. Tokens: {tokens}.")


if __name__ == "__main__":
    main(sys.argv[1:])
