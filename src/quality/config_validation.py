"""Validate the files a new city can break: settings, registry, Bronze contracts.

These checks run in CI and locally without Spark, Databricks, or any
credentials. They go beyond YAML parsing: each populated file must have
the expected structure and essential keys, so a broken configuration is
caught before the pipeline runs. Empty placeholder YAML files are
intentionally excluded - only populated files are validated.
"""

from pathlib import Path
from typing import Any

import yaml

from src.common.city_registry import find_registry_problems
from src.quality.contract_loader import get_table_rules, load_contract

# Silver contracts are checked by the step that reads them, and by its tests.
CONFIG_FILES: dict[str, str] = {
    "config/project.yml": "project",
    "config/city_registry.yml": "city_registry",
    "contracts/airbnb/bronze_listings.yml": "bronze_contract",
    "contracts/airbnb/bronze_neighbourhoods.yml": "bronze_contract",
    "contracts/airbnb/bronze_neighbourhood_geometry.yml": "bronze_contract",
}

# Each Bronze contract file carries exactly one top-level rules key named
# after its table (bronze_listings); the
# shared validator needs to know which key to read (F06.1).
BRONZE_CONTRACT_RULES_KEYS: dict[str, str] = {
    "contracts/airbnb/bronze_listings.yml": "bronze_listings",
    "contracts/airbnb/bronze_neighbourhoods.yml": "bronze_neighbourhoods",
    "contracts/airbnb/bronze_neighbourhood_geometry.yml": (
        "bronze_neighbourhood_geometry"
    ),
}


def _is_nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _is_nonempty_string_list(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(_is_nonempty_string(item) for item in value)
    )


def _validate_sources_section(sources: dict[str, Any], label: str) -> list[str]:
    """Check each source family and the files every city has."""
    errors: list[str] = []
    for family_name, family in sources.items():
        family_label = f"{label}: sources.{family_name}"
        if not isinstance(family, dict):
            errors.append(f"{family_label} must be a mapping")
            continue
        if not _is_nonempty_string(family.get("provider")):
            errors.append(f"{family_label}.provider must be a non-empty string")
        source_url = family.get("source_url")
        if not _is_nonempty_string(source_url) or not str(source_url).startswith(
            ("https://", "http://")
        ):
            errors.append(
                f"{family_label}.source_url must be an official https:// or http:// URL"
            )
        datasets = family.get("datasets")
        if not isinstance(datasets, dict) or len(datasets) == 0:
            errors.append(f"{family_label}.datasets must be a non-empty mapping")
            continue
        for dataset, spec in datasets.items():
            for key in ("file", "table_key"):
                if not isinstance(spec, dict) or not _is_nonempty_string(spec.get(key)):
                    errors.append(
                        f"{family_label}.datasets.{dataset}.{key} must be a "
                        "non-empty string"
                    )
    return errors


def validate_project_config(
    content: dict[str, Any],
    label: str = "config/project.yml",
) -> list[str]:
    """Check the expected sections and essential keys of project.yml."""
    errors: list[str] = []

    project = content.get("project")
    if not isinstance(project, dict):
        errors.append(f"{label}: 'project' section is missing or is not a mapping")
    elif not _is_nonempty_string(project.get("name")):
        errors.append(f"{label}: 'project.name' must be a non-empty string")

    databricks = content.get("databricks")
    if not isinstance(databricks, dict):
        errors.append(f"{label}: 'databricks' section is missing or is not a mapping")
    else:
        if not _is_nonempty_string(databricks.get("catalog")):
            errors.append(f"{label}: 'databricks.catalog' must be a non-empty string")
        schemas = databricks.get("schemas")
        if not isinstance(schemas, dict) or len(schemas) == 0:
            errors.append(f"{label}: 'databricks.schemas' must be a non-empty mapping")

    sources = content.get("sources")
    if not isinstance(sources, dict) or len(sources) == 0:
        errors.append(f"{label}: 'sources' must be a non-empty mapping")
    else:
        errors.extend(_validate_sources_section(sources, label))

    return errors


def validate_city_registry(
    content: dict[str, Any],
    label: str = "config/city_registry.yml",
) -> list[str]:
    """Check the stable city registry (F08.1) entry rules.

    The structural definition of a well-formed registry entry lives in
    src.common.city_registry.find_registry_problems so the runtime
    control plane and CI validation enforce one shared definition.
    """
    return [f"{label}: {problem}" for problem in find_registry_problems(content)]


def validate_bronze_contract(
    content: dict[str, Any],
    label: str = "contracts/airbnb/bronze_listings.yml",
    rules_key: str = "bronze_listings",
) -> list[str]:
    """Check the table, source and column information of a Bronze contract.

    rules_key is the contract's single top-level key (bronze_listings); each file is validated against its
    own key so the error messages name the table that failed.
    """
    try:
        rules = get_table_rules(content, rules_key)
    except TypeError as exc:
        return [f"{label}: {exc}"]

    errors: list[str] = []
    if not _is_nonempty_string(rules.get("table")):
        errors.append(f"{label}: '{rules_key}.table' must be a non-empty string")
    if not _is_nonempty_string(rules.get("source")):
        errors.append(f"{label}: '{rules_key}.source' must be a non-empty string")
    if not _is_nonempty_string_list(rules.get("required_columns")):
        errors.append(
            f"{label}: '{rules_key}.required_columns' must be a non-empty "
            "list of column names"
        )
    provenance = rules.get("provenance_columns")
    if provenance is not None and not _is_nonempty_string_list(provenance):
        errors.append(
            f"{label}: '{rules_key}.provenance_columns' must be a non-empty "
            "list of column names"
        )
    policy = rules.get("corrected_file_policy")
    if policy is not None and not _is_nonempty_string(policy):
        errors.append(
            f"{label}: '{rules_key}.corrected_file_policy' must be a non-empty string"
        )

    # Optional row-level quality policy (F06.2-T03): when a Bronze
    # contract declares one, its shape is enforced here so the
    # ingestion notebooks can consume it without hard-coded fields.
    row_validation = rules.get("row_validation")
    if row_validation is not None:
        if not isinstance(row_validation, dict):
            errors.append(f"{label}: '{rules_key}.row_validation' must be a mapping")
        else:
            if not _is_nonempty_string_list(row_validation.get("required_fields")):
                errors.append(
                    f"{label}: '{rules_key}.row_validation.required_fields' "
                    "must be a non-empty list of column names"
                )
            date_fields = row_validation.get("date_fields")
            if date_fields is not None and not _is_nonempty_string_list(date_fields):
                errors.append(
                    f"{label}: '{rules_key}.row_validation.date_fields' must "
                    "be a non-empty list of column names"
                )
            required_fields = row_validation.get("required_fields")
            if (
                _is_nonempty_string_list(required_fields)
                and _is_nonempty_string_list(date_fields)
                and any(field not in required_fields for field in date_fields)
            ):
                errors.append(
                    f"{label}: '{rules_key}.row_validation.date_fields' must "
                    "be a subset of required_fields"
                )
    return errors


VALIDATORS = {
    "project": validate_project_config,
    "city_registry": validate_city_registry,
    "bronze_contract": validate_bronze_contract,
}


def validate_config_files(repo_root: str | Path | None = None) -> None:
    """Validate every populated configuration and contract file.

    Raises ValueError listing every problem found, with each message naming
    the file and the missing or invalid key. Runs without Spark, Databricks,
    production tables or credentials.
    """
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    errors: list[str] = []

    for rel_path, kind in CONFIG_FILES.items():
        label = rel_path
        path = root / rel_path

        try:
            content = load_contract(path)
        except FileNotFoundError:
            errors.append(f"{label}: required file is missing")
            continue
        except yaml.YAMLError as exc:
            errors.append(f"{label}: invalid YAML: {exc}")
            continue
        except TypeError as exc:
            errors.append(f"{label}: {exc}")
            continue

        if not content:
            errors.append(f"{label}: file is empty; a populated mapping is required")
            continue

        if kind == "bronze_contract":
            errors.extend(
                validate_bronze_contract(
                    content, label, rules_key=BRONZE_CONTRACT_RULES_KEYS[rel_path]
                )
            )
        else:
            errors.extend(VALIDATORS[kind](content, label))

    if errors:
        raise ValueError(
            "YAML configuration/contract validation failed:\n- " + "\n- ".join(errors)
        )


def main() -> None:
    """Validate every populated file from the repository root."""
    validate_config_files()
    print("All populated YAML configuration and contract files are valid.")


if __name__ == "__main__":
    main()
