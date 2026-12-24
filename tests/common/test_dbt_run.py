from types import SimpleNamespace

import pytest

from src.common.dbt_run import dbt_environment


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
