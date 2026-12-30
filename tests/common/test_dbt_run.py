from types import SimpleNamespace

import pytest
import yaml

from src.common.dbt_run import dbt_environment
from src.common.environment import repo_root


def _config(**overrides):
    values = {"host": "https://example.test/", "client_id": "id", "client_secret": "s"}
    return SimpleNamespace(**{**values, **overrides})


def test_builds_dbt_variables_from_the_login():
    assert dbt_environment(_config(), ["abc"]) == {
        "DBT_HOST": "example.test",
        "DBT_HTTP_PATH": "/sql/1.0/warehouses/abc",
        "DBT_CLIENT_ID": "id",
        "DBT_ENV_SECRET_CLIENT_SECRET": "s",
    }


@pytest.mark.parametrize(
    "config, warehouses",
    [(_config(client_secret=None), ["abc"]), (_config(), []), (_config(), ["a", "b"])],
)
def test_stops_on_incomplete_login_or_unclear_warehouse(config, warehouses):
    with pytest.raises(SystemExit):
        dbt_environment(config, warehouses)


def test_job_and_local_dbt_point_at_the_dev_sandbox():
    bundle = yaml.safe_load((repo_root() / "databricks.yml").read_text())
    profile = yaml.safe_load((repo_root() / "dbt" / "profiles.yml").read_text())
    outputs = profile["trippilot"]["outputs"]

    assert bundle["targets"]["dev"]["variables"]["catalog"] == "trippilot_dev"
    assert {name: o["catalog"] for name, o in outputs.items()} == {
        "dev": "trippilot_dev"
    }


def test_release_uploads_the_dbt_tests():
    # A plain tests/** also matches dbt/tests, and dbt build in production then
    # has no singular tests to run. Only the Python tests stay out.
    bundle = yaml.safe_load((repo_root() / "databricks.yml").read_text())
    excluded = bundle["sync"]["exclude"]

    assert "tests/**/*.py" in excluded
    assert not {"tests/**", "/tests/**"} & set(excluded)
