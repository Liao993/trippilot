"""The quality table, its dashboard and the chosen quarter must agree."""

import json
import re

import yaml

from src.airbnb.city_files import chosen_quarter
from src.common.environment import repo_root


def test_dbt_and_the_file_commands_use_the_same_quarter():
    project = yaml.safe_load((repo_root() / "dbt/dbt_project.yml").read_text())
    assert project["vars"]["quarter"] == chosen_quarter()


def test_the_dashboard_shows_only_columns_of_the_quality_table():
    path = repo_root() / "dashboards/city_quality.lvdash.json"
    dashboard = json.loads(path.read_text())
    model = yaml.safe_load(
        (repo_root() / "dbt/models/gold/agg_city_quality.yml").read_text()
    )["models"][0]
    columns = {column["name"] for column in model["columns"]}
    sql = (repo_root() / "dbt/models/gold/agg_city_quality.sql").read_text()

    widget = dashboard["pages"][0]["layout"][0]["widget"]
    shown = [c["fieldName"] for c in widget["spec"]["encodings"]["columns"]]
    asked = [f["name"] for f in widget["queries"][0]["query"]["fields"]]

    assert shown == asked
    assert set(shown) == columns
    assert all(re.search(rf"\b{name}\b", sql) for name in columns)
