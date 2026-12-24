"""Tests for populated YAML configuration and contract validation.

These tests use small hardcoded inputs on purpose. They check the exact
structure rules without needing Spark, Databricks, a Volume, or real tables.
"""

import copy
import sys
from pathlib import Path

start = Path.cwd().resolve()
ROOT = next(
    (
        p
        for p in [start, *start.parents]
        if (p / "src").is_dir() and (p / "config/project.yml").is_file()
    ),
    None,
)
if ROOT is None:
    raise RuntimeError(
        "Cannot locate repository root. Open this notebook inside the Databricks Git folder."
    )
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
print("Repository root:", ROOT)

import pytest

from src.quality.config_validation import (
    SILVER_COLUMN_FROM_VALUES,
    SILVER_COLUMN_PARSE_VALUES,
    is_supported_column_type,
    validate_bronze_contract,
    validate_city_registry,
    validate_config_files,
    validate_project_config,
    validate_silver_contract,
)

PROJECT_CONFIG = {
    "project": {"name": "trippilot", "owner": "Henry"},
    "databricks": {
        "catalog": "trippilot_dev",
        "schemas": {"bronze": "bronze", "gold": "gold"},
    },
    "sources": {
        "airbnb": {
            "provider": "insideairbnb",
            "source_url": "https://insideairbnb.com/get-the-data/",
            "datasets": {
                "listings": {"file": "listings.csv.gz", "table_key": "bronze"}
            },
        }
    },
}

CITY_REGISTRY = {
    "version": 1,
    "cities": [
        {
            "city_id": "toronto",
            "slug": "toronto",
            "display_name": "Toronto",
            "country_code": "CA",
            "region": "Ontario",
            "timezone": "America/Toronto",
            "currency": "CAD",
            "latitude": 43.6532,
            "longitude": -79.3832,
            "enabled": True,
        }
    ],
}

BRONZE_CONTRACT = {
    "bronze_listings": {
        "table": "trippilot_dev.bronze.airbnb_listings_bronze",
        "source": "insideairbnb",
        "required_columns": ["id", "name", "price"],
        "source_types": "string",
        "write_policy": "replace_city_snapshot",
    }
}


def test_valid_project_config_passes():
    assert validate_project_config(PROJECT_CONFIG) == []


def test_missing_project_name_is_reported():
    broken = {**PROJECT_CONFIG, "project": {"owner": "Henry"}}
    errors = validate_project_config(broken)
    assert len(errors) == 1
    assert "config/project.yml" in errors[0]
    assert "project.name" in errors[0]


def test_missing_databricks_sections_are_reported():
    errors = validate_project_config({"project": {"name": "trippilot"}})
    assert any("'databricks'" in error for error in errors)
    assert any("'sources'" in error for error in errors)


def test_project_missing_source_url_is_reported():
    family = {
        key: value
        for key, value in PROJECT_CONFIG["sources"]["airbnb"].items()
        if key != "source_url"
    }
    broken = {**PROJECT_CONFIG, "sources": {"airbnb": family}}

    errors = validate_project_config(broken)

    assert any("source_url" in error for error in errors)


def _with_datasets(datasets):
    family = {**PROJECT_CONFIG["sources"]["airbnb"], "datasets": datasets}
    return {**PROJECT_CONFIG, "sources": {"airbnb": family}}


def test_project_empty_datasets_is_reported():
    errors = validate_project_config(_with_datasets({}))

    assert any("datasets" in error for error in errors)


def test_project_dataset_without_table_key_is_reported():
    errors = validate_project_config(_with_datasets({"listings": {"file": "a.csv"}}))

    assert any("table_key" in error for error in errors)


def test_empty_databricks_schemas_is_reported():
    broken = {
        **PROJECT_CONFIG,
        "databricks": {"catalog": "trippilot_dev", "schemas": {}},
    }
    errors = validate_project_config(broken)
    assert any("databricks.schemas" in error for error in errors)


def test_valid_city_registry_passes():
    assert validate_city_registry(CITY_REGISTRY) == []


def test_city_registry_missing_version_is_reported():
    errors = validate_city_registry({"cities": CITY_REGISTRY["cities"]})

    assert any("version" in error for error in errors)


def test_city_registry_bad_version_is_reported():
    errors = validate_city_registry({**CITY_REGISTRY, "version": 0})

    assert any("version" in error for error in errors)


def test_empty_cities_list_is_reported():
    errors = validate_city_registry({"version": 1, "cities": []})
    assert len(errors) == 1
    assert "'cities'" in errors[0]


def test_city_entry_missing_enabled_is_reported():
    broken_entry = {
        key: value
        for key, value in CITY_REGISTRY["cities"][0].items()
        if key != "enabled"
    }
    errors = validate_city_registry({**CITY_REGISTRY, "cities": [broken_entry]})
    assert len(errors) == 1
    assert "cities[0]" in errors[0]
    assert "enabled" in errors[0]


def test_city_entry_with_blank_id_is_reported():
    broken = {
        **CITY_REGISTRY,
        "cities": [{**CITY_REGISTRY["cities"][0], "city_id": "   "}],
    }
    errors = validate_city_registry(broken)

    assert any("'city_id'" in error for error in errors)


def test_city_entry_slug_mismatch_is_reported():
    broken = {
        **CITY_REGISTRY,
        "cities": [{**CITY_REGISTRY["cities"][0], "slug": "yyz"}],
    }
    errors = validate_city_registry(broken)

    assert any("must equal the immutable city_id" in error for error in errors)


def test_city_entry_bad_country_code_is_reported():
    broken = {
        **CITY_REGISTRY,
        "cities": [{**CITY_REGISTRY["cities"][0], "country_code": "CAN"}],
    }
    errors = validate_city_registry(broken)

    assert any("ISO 3166-1" in error for error in errors)


def test_city_entry_bad_timezone_is_reported():
    broken = {
        **CITY_REGISTRY,
        "cities": [{**CITY_REGISTRY["cities"][0], "timezone": "EST"}],
    }
    errors = validate_city_registry(broken)

    assert any("IANA timezone" in error for error in errors)


def test_city_duplicate_ids_are_reported():
    broken = {
        **CITY_REGISTRY,
        "cities": [*CITY_REGISTRY["cities"], *CITY_REGISTRY["cities"]],
    }
    errors = validate_city_registry(broken)

    assert any("duplicate city_id" in error for error in errors)


def test_valid_bronze_contract_passes():
    assert validate_bronze_contract(BRONZE_CONTRACT) == []


def test_bronze_missing_required_columns_is_reported():
    broken = {"bronze_listings": {"table": "a.b.c", "source": "insideairbnb"}}
    errors = validate_bronze_contract(broken)
    assert len(errors) == 1
    assert "bronze_listings.required_columns" in errors[0]


def test_bronze_valid_provenance_columns_pass():
    contract = {
        "bronze_listings": {
            **BRONZE_CONTRACT["bronze_listings"],
            "provenance_columns": ["_source", "_city", "_source_file_id"],
        }
    }

    assert validate_bronze_contract(contract) == []


def test_bronze_empty_provenance_column_names_are_reported():
    contract = {
        "bronze_listings": {
            **BRONZE_CONTRACT["bronze_listings"],
            "provenance_columns": ["_source", ""],
        }
    }

    errors = validate_bronze_contract(contract)
    assert len(errors) == 1
    assert "bronze_listings.provenance_columns" in errors[0]


def test_bronze_valid_corrected_file_policy_passes():
    contract = {
        "bronze_listings": {
            **BRONZE_CONTRACT["bronze_listings"],
            "corrected_file_policy": "explicit_reprocess_replace_slice",
        }
    }

    assert validate_bronze_contract(contract) == []


def test_bronze_empty_corrected_file_policy_is_reported():
    contract = {
        "bronze_listings": {
            **BRONZE_CONTRACT["bronze_listings"],
            "corrected_file_policy": "",
        }
    }

    errors = validate_bronze_contract(contract)
    assert len(errors) == 1
    assert "bronze_listings.corrected_file_policy" in errors[0]


def test_bronze_missing_table_section_is_reported():
    errors = validate_bronze_contract({})
    assert len(errors) == 1
    assert "bronze_listings.yml" in errors[0]


def test_bronze_empty_column_list_is_reported():
    broken = {
        "bronze_listings": {
            **BRONZE_CONTRACT["bronze_listings"],
            "required_columns": [],
        }
    }
    errors = validate_bronze_contract(broken)
    assert any("required_columns" in error for error in errors)


def test_validate_config_files_passes_on_real_repo_files():
    validate_config_files(ROOT)


def test_validate_config_files_reports_invalid_yaml(tmp_path):
    valid_project_yml = (
        "project:\n"
        "  name: trippilot\n"
        "databricks:\n"
        "  catalog: trippilot_dev\n"
        "  schemas:\n"
        "    bronze: bronze\n"
        "sources:\n"
        "  airbnb:\n"
        "    provider: insideairbnb\n"
        "    source_url: https://insideairbnb.com/get-the-data/\n"
        "    datasets:\n"
        "      listings:\n"
        "        file: listings.csv.gz\n"
        "        table_key: bronze\n"
    )
    valid_bronze_yml = (
        "bronze_listings:\n"
        "  table: a.b.c\n"
        "  source: insideairbnb\n"
        "  required_columns:\n"
        "    - id\n"
    )
    (tmp_path / "config").mkdir()
    (tmp_path / "contracts").mkdir()
    (tmp_path / "config/project.yml").write_text(valid_project_yml, encoding="utf-8")
    (tmp_path / "config/city_registry.yml").write_text(
        "cities: [unclosed", encoding="utf-8"
    )
    (tmp_path / "contracts/airbnb").mkdir(parents=True)
    (tmp_path / "contracts/airbnb/bronze_listings.yml").write_text(
        valid_bronze_yml, encoding="utf-8"
    )

    with pytest.raises(ValueError) as excinfo:
        validate_config_files(tmp_path)
    assert "invalid YAML" in str(excinfo.value)
    assert "config/city_registry.yml" in str(excinfo.value)


# F09.1: a structurally valid Silver contract, one representative
# column per declared shape (string, typed cast, money, percent,
# boolean, date, timestamp, provenance, quality, registry-derived,
# normalization-derived).
SILVER_CONTRACT = {
    "silver_listings": {
        "version": 1,
        "table": "trippilot_dev.silver.airbnb_listings_silver",
        "input": "bronze_listings",
        "grain": "one source listing observation per (city_id, snapshot_date, listing_id)",
        "primary_key": ["city_id", "snapshot_date", "listing_id"],
        "write_policy": "replace_city_snapshot",
        "currency_source": "city_registry",
        "columns": [
            {"name": "listing_id", "source": "id", "type": "string", "nullable": False},
            {
                "name": "price",
                "source": "price",
                "type": "decimal(10,2)",
                "parse": "money",
                "nullable": True,
            },
            {
                "name": "host_response_rate",
                "source": "host_response_rate",
                "type": "int",
                "parse": "percent",
                "nullable": True,
            },
            {
                "name": "instant_bookable",
                "source": "instant_bookable",
                "type": "boolean",
                "nullable": True,
            },
            {
                "name": "last_review",
                "source": "last_review",
                "type": "date",
                "nullable": True,
            },
            {
                "name": "source_ingested_at_utc",
                "source": "_ingested_at_utc",
                "type": "timestamp",
                "nullable": False,
            },
            {"name": "city_id", "source": "_city", "type": "string", "nullable": False},
            {
                "name": "snapshot_date",
                "source": "_snapshot_date",
                "type": "string",
                "nullable": False,
            },
            {
                "name": "bronze_quality_status",
                "source": "_quality_status",
                "type": "string",
                "nullable": False,
            },
            {
                "name": "currency",
                "from": "city_registry",
                "registry_key": "currency",
                "type": "string",
                "nullable": False,
            },
            {
                "name": "normalization_issues",
                "from": "normalization",
                "type": "array<string>",
                "nullable": False,
            },
            {
                "name": "country",
                "from": "city_registry",
                "registry_key": "country_name",
                "type": "string",
                "nullable": False,
            },
            {
                "name": "has_wifi",
                "from": "amenity_search",
                "type": "boolean",
                "nullable": True,
                "patterns": ["wifi", "wi-fi"],
                "remove_patterns": [],
            },
        ],
        "lineage": {
            "bronze_provenance_map": {
                "_city": "city_id",
                "_ingested_at_utc": "source_ingested_at_utc",
            },
            "bronze_quality_map": {"_quality_status": "bronze_quality_status"},
        },
        "exclusions": [{"column": "bathrooms", "reason": "deprecated by the source"}],
        "normalization": {
            "blank_policy": "blank_to_null",
            "boolean_values": {"t": True, "f": False},
            "issues_column": "normalization_issues",
        },
    }
}


def _silver_content():
    return copy.deepcopy(SILVER_CONTRACT)


def test_validate_config_files_reports_missing_file(tmp_path):
    with pytest.raises(ValueError) as excinfo:
        validate_config_files(tmp_path)
    message = str(excinfo.value)
    for rel in [
        "config/project.yml",
        "config/city_registry.yml",
        "contracts/airbnb/bronze_listings.yml",
        "contracts/airbnb/silver_listings.yml",
    ]:
        assert rel in message
    assert "required file is missing" in message


# ---------------------------------------------------------------------
# Silver contract validation (F09.1)
# ---------------------------------------------------------------------


def test_valid_silver_contract_passes():
    assert validate_silver_contract(_silver_content()) == []


def test_silver_contract_reports_wrong_rules_key():
    content = {"silver_calendar": _silver_content()["silver_listings"]}
    errors = validate_silver_contract(content)
    assert any("Missing rules for table" in error for error in errors)


def test_silver_missing_version_is_reported():
    content = _silver_content()
    del content["silver_listings"]["version"]
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "version" in errors[0]


def test_silver_bad_version_is_reported():
    content = _silver_content()
    content["silver_listings"]["version"] = "1"
    errors = validate_silver_contract(content)
    assert any("version" in error for error in errors)


def test_silver_missing_descriptors_are_reported():
    content = _silver_content()
    rules = content["silver_listings"]
    del rules["table"]
    del rules["input"]
    del rules["grain"]
    del rules["currency_source"]
    errors = validate_silver_contract(content)
    assert len(errors) == 4
    for key in ("table", "input", "grain", "currency_source"):
        assert any(key in error for error in errors)


def test_silver_bad_column_type_is_reported():
    content = _silver_content()
    content["silver_listings"]["columns"][1]["type"] = "number"
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "price" in errors[0]


def test_silver_column_with_both_inputs_is_reported():
    content = _silver_content()
    column = content["silver_listings"]["columns"][1]
    column["from"] = "city_registry"
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "exactly one of 'source'" in errors[0]


def test_silver_column_with_neither_input_is_reported():
    content = _silver_content()
    del content["silver_listings"]["columns"][1]["source"]
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "exactly one of 'source'" in errors[0]


def test_silver_unknown_from_value_is_reported():
    content = _silver_content()
    content["silver_listings"]["columns"][8]["from"] = "magic"
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "'from'" in errors[0]


def test_silver_city_registry_column_needs_registry_key():
    content = _silver_content()
    del content["silver_listings"]["columns"][9]["registry_key"]
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "registry_key" in errors[0]


def test_silver_amenity_search_needs_patterns():
    content = _silver_content()
    del content["silver_listings"]["columns"][12]["patterns"]
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "patterns" in errors[0]


def test_silver_amenity_search_must_be_boolean():
    content = _silver_content()
    content["silver_listings"]["columns"][12]["type"] = "string"
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "boolean" in errors[0]


def test_silver_unknown_parse_marker_is_reported():
    content = _silver_content()
    content["silver_listings"]["columns"][2]["parse"] = "fraction"
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "parse marker" in errors[0]


def test_silver_duplicate_column_is_reported():
    content = _silver_content()
    rules = content["silver_listings"]
    rules["columns"].append(copy.deepcopy(rules["columns"][0]))
    errors = validate_silver_contract(content)
    assert any("declared twice" in error for error in errors)


def test_silver_missing_nullable_flag_is_reported():
    content = _silver_content()
    del content["silver_listings"]["columns"][0]["nullable"]
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "nullable" in errors[0]


def test_silver_primary_key_must_be_declared():
    content = _silver_content()
    content["silver_listings"]["primary_key"] = ["city_id", "not_a_column"]
    errors = validate_silver_contract(content)
    assert len(errors) == 1
    assert "undeclared columns" in errors[0]


def test_silver_excluded_column_cannot_be_declared():
    content = _silver_content()
    rules = content["silver_listings"]
    rules["columns"].append(
        {"name": "bathrooms", "source": "bathrooms", "type": "string", "nullable": True}
    )
    errors = validate_silver_contract(content)
    assert any("also declared" in error for error in errors)


def test_silver_exclusion_needs_a_reason():
    content = _silver_content()
    content["silver_listings"]["exclusions"] = [{"column": "bathrooms"}]
    errors = validate_silver_contract(content)
    assert any("'column' and 'reason'" in error for error in errors)


def test_silver_issues_column_must_be_declared():
    content = _silver_content()
    rules = content["silver_listings"]
    rules["normalization"]["issues_column"] = "issues"
    errors = validate_silver_contract(content)
    assert any("issues_column" in error for error in errors)


def test_silver_lineage_target_must_be_declared():
    content = _silver_content()
    rules = content["silver_listings"]
    rules["lineage"]["bronze_quality_map"]["_quality_status"] = "quality_status"
    errors = validate_silver_contract(content)
    assert any("not a declared column" in error for error in errors)


def test_silver_boolean_values_must_map_t_and_f():
    content = _silver_content()
    rules = content["silver_listings"]
    rules["normalization"]["boolean_values"] = {"t": "true", "f": "false"}
    errors = validate_silver_contract(content)
    assert any("boolean_values" in error for error in errors)


def test_supported_column_type_matrix():
    supported = [
        "string",
        "boolean",
        "date",
        "timestamp",
        "int",
        "long",
        "array<string>",
        "decimal(10,2)",
        "decimal(9,6)",
        "decimal(1,0)",
    ]
    for column_type in supported:
        assert is_supported_column_type(column_type), column_type

    unsupported = [
        "number",
        "float",
        "double",
        "decimal",
        "decimal(10)",
        "decimal(10,2,3)",
        "decimal(0,2)",
        "decimal(10,-2)",
        "",
        None,
        42,
    ]
    for column_type in unsupported:
        assert not is_supported_column_type(column_type), column_type


def test_silver_marker_sets_are_closed():
    assert SILVER_COLUMN_FROM_VALUES == frozenset(
        {"city_registry", "normalization", "amenity_search"}
    )
    assert SILVER_COLUMN_PARSE_VALUES == frozenset({"money", "percent"})
