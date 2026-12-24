import pytest

from src.common.environment import TABLES, resolve_table, validate_catalog


def test_the_catalog_is_the_only_difference_between_environments():
    for name, table in TABLES.items():
        assert resolve_table(name, "trippilot_test") == f"trippilot_test.{table}"
        assert resolve_table(name, "trippilot_prod") == f"trippilot_prod.{table}"
        assert table.split(".")[0] in {"bronze", "silver"}


def test_unknown_table_is_refused():
    with pytest.raises(ValueError):
        resolve_table("gold", "trippilot_test")


@pytest.mark.parametrize("catalog", ["", "test", "main", "trippilot_x; DROP", None])
def test_a_foreign_catalog_name_is_refused(catalog):
    with pytest.raises(ValueError):
        validate_catalog(catalog)
