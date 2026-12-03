"""Validate TripPilot's populated YAML configuration and contract files.

These checks run in CI and locally without Spark, Databricks, or any
credentials. They go beyond YAML parsing: each populated file must have
the expected structure and essential keys, so a broken configuration is
caught before the pipeline runs. Empty placeholder YAML files are
intentionally excluded - only populated files are validated.
"""

import re
from pathlib import Path
from typing import Any

import yaml

from src.common.city_registry import find_registry_problems
from src.common.source_manifest import SUPPORTED_FILE_TYPES
from src.quality.contract_loader import get_table_rules, load_contract

# The populated files this validation covers, mapped to their validators.
# The former empty placeholder files (config/alerts.yml, config/jobs.yml,
# config/model.yml, config/slos.yml and the empty operational contracts
# exclusion.yml, pipeline_runs.yml and quality_results.yml) were removed
# in the pre-F06 repository cleanup; a future feature that needs one of
# them should create it populated, and list it here.
CONFIG_FILES: dict[str, str] = {
    "config/project.yml": "project",
    "config/city_registry.yml": "city_registry",
    "contracts/airbnb/bronze_listings.yml": "bronze_contract",
    "contracts/airbnb/bronze_calendar.yml": "bronze_contract",
    "contracts/airbnb/bronze_reviews.yml": "bronze_contract",
    "contracts/airbnb/bronze_listings_summary.yml": "bronze_contract",
    "contracts/airbnb/bronze_reviews_summary.yml": "bronze_contract",
    "contracts/airbnb/bronze_neighbourhoods.yml": "bronze_contract",
    "contracts/airbnb/bronze_neighbourhood_geometry.yml": "bronze_contract",
    # F09.1: the normalized detailed-listings Silver contract.
    "contracts/airbnb/silver_listings.yml": "silver_contract",
    # F09.2: business-validation rules over that Silver product.
    "contracts/airbnb/silver_listings_validation.yml": "silver_validation_contract",
    # F10.2: the neighbourhood reference & geometry Silver contract.
    "contracts/airbnb/silver_neighbourhoods.yml": "silver_neighbourhood_contract",
    "contracts/ops/source_file_manifest.yml": "source_manifest_contract",
}

# Each Bronze contract file carries exactly one top-level rules key named
# after its table (bronze_listings, bronze_calendar, bronze_reviews); the
# shared validator needs to know which key to read (F06.1).
BRONZE_CONTRACT_RULES_KEYS: dict[str, str] = {
    "contracts/airbnb/bronze_listings.yml": "bronze_listings",
    "contracts/airbnb/bronze_calendar.yml": "bronze_calendar",
    "contracts/airbnb/bronze_reviews.yml": "bronze_reviews",
    "contracts/airbnb/bronze_listings_summary.yml": "bronze_listings_summary",
    "contracts/airbnb/bronze_reviews_summary.yml": "bronze_reviews_summary",
    "contracts/airbnb/bronze_neighbourhoods.yml": "bronze_neighbourhoods",
    "contracts/airbnb/bronze_neighbourhood_geometry.yml": (
        "bronze_neighbourhood_geometry"
    ),
}

# The Silver contract carries exactly one top-level rules key, like the
# Bronze contracts (F09.1).
SILVER_CONTRACT_RULES_KEYS: dict[str, str] = {
    "contracts/airbnb/silver_listings.yml": "silver_listings",
}

# Column types a Silver contract may declare. decimal(p, s) carries its
# precision/scale explicitly; identifiers stay strings and counts stay
# ints by design - the types are a contract, never an inference.
_SIMPLE_COLUMN_TYPES = frozenset(
    {"string", "boolean", "date", "timestamp", "int", "long", "array<string>"}
)
_DECIMAL_TYPE_PATTERN = re.compile(r"^decimal\(([0-9]+),([0-9]+)\)$")


def is_supported_column_type(column_type: Any) -> bool:
    """Return whether a Silver contract column type is supported."""
    if not isinstance(column_type, str):
        return False
    if column_type in _SIMPLE_COLUMN_TYPES:
        return True
    match = _DECIMAL_TYPE_PATTERN.match(column_type)
    return bool(match) and int(match.group(1)) > 0 and int(match.group(2)) >= 0


# Parse markers a Silver contract column may carry beyond its type
# (F09.1: money strips currency symbol and thousands separators,
# percent strips the '%' sign).
SILVER_COLUMN_PARSE_VALUES = frozenset({"money", "percent"})
# Derivation markers for columns with no Bronze source (registry
# currency, the normalization-issues outcome).
SILVER_COLUMN_FROM_VALUES = frozenset(
    {"city_registry", "normalization", "amenity_search"}
)

# Registry-derived Silver columns declare which city-registry field
# they take their value from.
SILVER_REGISTRY_KEY_VALUES = frozenset({"currency", "country_name"})

# Check types a validation rule may declare (F09.2); the runtime
# (src/airbnb/listings_validation.py) and this validator share one
# definition, like the Silver column markers above.
VALIDATION_CHECK_VALUES = frozenset(
    {
        "required",
        "bronze_status_valid",
        "not_null",
        "positive",
        "range",
        "all_not_null",
        "array_empty",
        "vocabulary",
    }
)
# Rule severities (F09.2): reject excludes the row to the rejected
# table with its codes; warning retains it with the codes recorded.
VALIDATION_SEVERITY_VALUES = frozenset({"reject", "warning"})


def _is_nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _is_nonempty_string_list(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(_is_nonempty_string(item) for item in value)
    )


def _validate_sources_section(sources: dict[str, Any], label: str) -> list[str]:
    """Check the per-family city/dataset source registry (F08.2).

    City keys are immutable city_ids registered in
    config/city_registry.yml (cross-checked separately in
    validate_config_files, which sees both files). City enablement is
    owned by the registry, so an 'enabled' flag here is an error.
    """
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
        cities = family.get("cities")
        if not isinstance(cities, dict) or len(cities) == 0:
            errors.append(
                f"{family_label}.cities must be a non-empty mapping keyed by "
                "registered city_id"
            )
            continue
        for city_id, city in cities.items():
            city_label = f"{family_label}.cities.{city_id}"
            if not isinstance(city, dict):
                errors.append(f"{city_label} must be a mapping")
                continue
            if "enabled" in city:
                errors.append(
                    f"{city_label}: city enablement lives ONLY in "
                    "config/city_registry.yml; remove the 'enabled' flag "
                    "from project.yml"
                )
            datasets = city.get("datasets")
            if not isinstance(datasets, dict) or len(datasets) == 0:
                errors.append(
                    f"{city_label}.datasets must be a non-empty mapping of "
                    "controlled dataset tags"
                )
                continue
            for dataset, spec in datasets.items():
                dataset_label = f"{city_label}.datasets.{dataset}"
                if not isinstance(spec, dict):
                    errors.append(f"{dataset_label} must be a mapping")
                    continue
                if not _is_nonempty_string(spec.get("file")):
                    errors.append(f"{dataset_label}.file must be a non-empty string")
                file_type = spec.get("file_type")
                if (
                    not _is_nonempty_string(file_type)
                    or str(file_type) not in SUPPORTED_FILE_TYPES
                ):
                    errors.append(
                        f"{dataset_label}.file_type must be one of the "
                        f"supported file types {SUPPORTED_FILE_TYPES}"
                    )
                if not _is_nonempty_string(spec.get("required_identifier")):
                    errors.append(
                        f"{dataset_label}.required_identifier must be a "
                        "non-empty string"
                    )
                if (
                    _is_nonempty_string(spec.get("file"))
                    and _is_nonempty_string(file_type)
                    and str(file_type) in SUPPORTED_FILE_TYPES
                    and not str(spec["file"]).endswith(f".{file_type}")
                ):
                    errors.append(
                        f"{dataset_label}.file {spec['file']!r} does not end "
                        f"with the declared file_type {file_type!r}"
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


def validate_source_city_registration(
    project_content: dict[str, Any],
    registry_content: dict[str, Any],
    label: str = "config/project.yml",
    registry_label: str = "config/city_registry.yml",
) -> list[str]:
    """Cross-check project.yml source cities against the registry (F08.2).

    Every sources.<family>.cities key must be an immutable city_id
    registered in config/city_registry.yml; a city that is only in
    project.yml can never be ingested, and its datasets would silently
    detach from the registry's enablement and metadata.
    """
    errors: list[str] = []
    cities = registry_content.get("cities")
    registered = {
        entry.get("city_id")
        for entry in (cities or [])
        if isinstance(entry, dict) and _is_nonempty_string(entry.get("city_id"))
    }
    sources = project_content.get("sources")
    if not isinstance(sources, dict):
        return errors
    for family_name, family in sources.items():
        if not isinstance(family, dict) or not isinstance(family.get("cities"), dict):
            continue
        for city_id in family["cities"]:
            if city_id not in registered:
                errors.append(
                    f"{label}: sources.{family_name}.cities.{city_id} is not a "
                    f"city_id registered in {registry_label}"
                )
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

    rules_key is the contract's single top-level key (bronze_listings,
    bronze_calendar, bronze_reviews); each file is validated against its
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


def validate_silver_contract(
    content: dict[str, Any],
    label: str = "contracts/airbnb/silver_listings.yml",
    rules_key: str = "silver_listings",
) -> list[str]:
    """Check the structure of a normalized Silver contract (F09.1).

    rules_key is the contract's single top-level key. The checks mirror
    what the Silver transformation enforces at runtime: a version, the
    canonical table, an input, a grain and primary key drawn from the
    declared columns, unique column names with supported types and a
    single input each (Bronze `source` or `from` derivation), lineage
    maps whose targets are declared columns, exclusions that name a
    reason and are not also declared, and a normalization section that
    declares its issues column and the t/f boolean mapping.
    """
    try:
        rules = get_table_rules(content, rules_key)
    except TypeError as exc:
        return [f"{label}: {exc}"]

    errors: list[str] = []

    version = rules.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        errors.append(f"{label}: '{rules_key}.version' must be a positive integer")

    for key in ("table", "input", "grain", "currency_source"):
        if not _is_nonempty_string(rules.get(key)):
            errors.append(f"{label}: '{rules_key}.{key}' must be a non-empty string")

    columns = rules.get("columns")
    declared: set[str] = set()
    if not isinstance(columns, list) or not columns:
        errors.append(f"{label}: '{rules_key}.columns' must be a non-empty list")
        columns = []
    for entry in columns:
        if not isinstance(entry, dict):
            errors.append(f"{label}: '{rules_key}.columns' entries must be mappings")
            continue
        name = entry.get("name")
        if not _is_nonempty_string(name):
            errors.append(f"{label}: column entry needs a non-empty 'name'")
            continue
        if name in declared:
            errors.append(f"{label}: column {name!r} is declared twice")
            continue
        declared.add(name)
        column_label = f"{label}: column {name!r}"

        has_source = _is_nonempty_string(entry.get("source"))
        has_from = _is_nonempty_string(entry.get("from"))
        if has_source == has_from:
            errors.append(
                f"{column_label}: must declare exactly one of 'source' "
                "(Bronze column) or 'from' (derived input)"
            )
        elif has_from and entry["from"] not in SILVER_COLUMN_FROM_VALUES:
            errors.append(
                f"{column_label}: unknown 'from' value {entry['from']!r}; "
                f"expected one of {sorted(SILVER_COLUMN_FROM_VALUES)}"
            )
        elif (
            has_from
            and entry["from"] == "city_registry"
            and entry.get("registry_key") not in SILVER_REGISTRY_KEY_VALUES
        ):
            errors.append(
                f"{column_label}: city_registry columns must declare "
                f"'registry_key' one of {sorted(SILVER_REGISTRY_KEY_VALUES)}"
            )
        elif has_from and entry["from"] == "amenity_search":
            if entry.get("type") != "boolean":
                errors.append(f"{column_label}: amenity_search columns must be boolean")
            if not _is_nonempty_string_list(entry.get("patterns")):
                errors.append(
                    f"{column_label}: amenity_search columns need a non-empty "
                    "'patterns' list of non-blank strings"
                )
            remove_patterns = entry.get("remove_patterns", [])
            if not isinstance(remove_patterns, list) or any(
                not isinstance(pattern, str) or not pattern.strip()
                for pattern in remove_patterns
            ):
                errors.append(
                    f"{column_label}: 'remove_patterns' must be a list of "
                    "non-blank strings"
                )

        if not is_supported_column_type(entry.get("type")):
            errors.append(f"{column_label}: unsupported type {entry.get('type')!r}")

        parse = entry.get("parse")
        if parse is not None and (
            not _is_nonempty_string(parse) or parse not in SILVER_COLUMN_PARSE_VALUES
        ):
            errors.append(
                f"{column_label}: unknown parse marker {parse!r}; expected "
                f"one of {sorted(SILVER_COLUMN_PARSE_VALUES)}"
            )

        if not isinstance(entry.get("nullable"), bool):
            errors.append(f"{column_label}: 'nullable' must be boolean")

    primary_key = rules.get("primary_key")
    if not _is_nonempty_string_list(primary_key):
        errors.append(
            f"{label}: '{rules_key}.primary_key' must be a non-empty list of "
            "column names"
        )
    elif declared:
        missing = [name for name in primary_key if name not in declared]
        if missing:
            errors.append(
                f"{label}: '{rules_key}.primary_key' names undeclared "
                f"columns: {missing}"
            )

    lineage = rules.get("lineage")
    if not isinstance(lineage, dict):
        errors.append(f"{label}: '{rules_key}.lineage' must be a mapping")
    else:
        for map_key in ("bronze_provenance_map", "bronze_quality_map"):
            mapping = lineage.get(map_key)
            if not isinstance(mapping, dict) or not mapping:
                errors.append(
                    f"{label}: '{rules_key}.lineage.{map_key}' must be a "
                    "non-empty mapping"
                )
                continue
            for bronze_column, silver_column in mapping.items():
                if not _is_nonempty_string(bronze_column) or not _is_nonempty_string(
                    silver_column
                ):
                    errors.append(
                        f"{label}: '{rules_key}.lineage.{map_key}' entries must "
                        "be non-empty strings"
                    )
                elif declared and silver_column not in declared:
                    errors.append(
                        f"{label}: lineage target {silver_column!r} is not a "
                        "declared column"
                    )

    exclusions = rules.get("exclusions")
    if exclusions is not None:
        if not isinstance(exclusions, list) or not exclusions:
            errors.append(
                f"{label}: '{rules_key}.exclusions' must be a non-empty list "
                "when present"
            )
        else:
            for entry in exclusions:
                if (
                    not isinstance(entry, dict)
                    or not _is_nonempty_string(entry.get("column"))
                    or not _is_nonempty_string(entry.get("reason"))
                ):
                    errors.append(
                        f"{label}: '{rules_key}.exclusions' entries need "
                        "'column' and 'reason'"
                    )
                    continue
                if declared and entry["column"] in declared:
                    errors.append(
                        f"{label}: excluded column {entry['column']!r} is also "
                        "declared as a column"
                    )

    normalization = rules.get("normalization")
    if not isinstance(normalization, dict) or not normalization:
        errors.append(
            f"{label}: '{rules_key}.normalization' must be a non-empty mapping"
        )
    else:
        issues_column = normalization.get("issues_column")
        if not _is_nonempty_string(issues_column):
            errors.append(
                f"{label}: '{rules_key}.normalization.issues_column' must be "
                "a non-empty string"
            )
        elif declared and issues_column not in declared:
            errors.append(
                f"{label}: '{rules_key}.normalization.issues_column' must be "
                "a declared column"
            )
        if normalization.get("boolean_values") != {"t": True, "f": False}:
            errors.append(
                f"{label}: '{rules_key}.normalization.boolean_values' must "
                "map t -> true and f -> false"
            )
        if not _is_nonempty_string(normalization.get("blank_policy")):
            errors.append(
                f"{label}: '{rules_key}.normalization.blank_policy' must be "
                "a non-empty string"
            )

    return errors


def validate_silver_validation_contract(
    content: dict[str, Any],
    label: str = "contracts/airbnb/silver_listings_validation.yml",
) -> list[str]:
    """Check the structure of the F09.2 business-validation contract.

    Mirrors what the runtime enforces: a version, the input/accepted/
    rejected targets, the composite primary key, rules with unique
    reason codes, known severities and checks, non-empty fields and
    rationales, well-formed params for the parameterized checks, and a
    duplicate policy with the comparison exclusions, the ordered
    tie-break and both disposition codes.
    """
    rules_key = "silver_listings_validation"
    try:
        rules = get_table_rules(content, rules_key)
    except TypeError as exc:
        return [f"{label}: {exc}"]

    errors: list[str] = []

    version = rules.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        errors.append(f"{label}: '{rules_key}.version' must be a positive integer")

    for key in ("input", "accepted_table", "rejected_table"):
        if not _is_nonempty_string(rules.get(key)):
            errors.append(f"{label}: '{rules_key}.{key}' must be a non-empty string")

    if not _is_nonempty_string_list(rules.get("primary_key")):
        errors.append(
            f"{label}: '{rules_key}.primary_key' must be a non-empty list "
            "of column names"
        )

    rule_list = rules.get("rules")
    if not isinstance(rule_list, list) or not rule_list:
        errors.append(f"{label}: '{rules_key}.rules' must be a non-empty list")
    else:
        seen: set[str] = set()
        for entry in rule_list:
            if not isinstance(entry, dict):
                errors.append(f"{label}: '{rules_key}.rules' entries must be mappings")
                continue
            code = entry.get("reason_code")
            if not _is_nonempty_string(code):
                errors.append(f"{label}: rule entry needs a non-empty 'reason_code'")
                continue
            if code in seen:
                errors.append(f"{label}: reason_code {code!r} is declared twice")
                continue
            seen.add(code)
            rule_label = f"{label}: rule {code!r}"
            if entry.get("severity") not in VALIDATION_SEVERITY_VALUES:
                errors.append(
                    f"{rule_label}: 'severity' must be one of "
                    f"{sorted(VALIDATION_SEVERITY_VALUES)}"
                )
            check = entry.get("check")
            if check not in VALIDATION_CHECK_VALUES:
                errors.append(
                    f"{rule_label}: 'check' must be one of "
                    f"{sorted(VALIDATION_CHECK_VALUES)}"
                )
            if not _is_nonempty_string_list(entry.get("fields")):
                errors.append(
                    f"{rule_label}: 'fields' must be a non-empty list of column names"
                )
            if not _is_nonempty_string(entry.get("rationale")):
                errors.append(f"{rule_label}: 'rationale' must be a non-empty string")
            params = entry.get("params")
            if check == "range":
                if not isinstance(params, dict):
                    errors.append(f"{rule_label}: range checks need a 'params' mapping")
                else:
                    for bound in ("min", "max"):
                        value = params.get(bound)
                        if isinstance(value, bool) or not isinstance(
                            value, (int, float)
                        ):
                            errors.append(
                                f"{rule_label}: params.{bound} must be a number"
                            )
            elif check == "vocabulary":
                values = params.get("values") if isinstance(params, dict) else None
                if not _is_nonempty_string_list(values):
                    errors.append(
                        f"{rule_label}: vocabulary checks need "
                        "'params.values' as a non-empty list of non-blank "
                        "strings"
                    )
            elif params is not None:
                errors.append(f"{rule_label}: check {check!r} takes no 'params'")

    policy = rules.get("duplicate_policy")
    if not isinstance(policy, dict) or not policy:
        errors.append(
            f"{label}: '{rules_key}.duplicate_policy' must be a non-empty mapping"
        )
    else:
        if not _is_nonempty_string_list(policy.get("comparison_exclude_columns")):
            errors.append(
                f"{label}: 'duplicate_policy.comparison_exclude_columns' "
                "must be a non-empty list of column names"
            )
        exact = policy.get("exact_duplicate")
        if not isinstance(exact, dict):
            errors.append(
                f"{label}: 'duplicate_policy.exact_duplicate' must be a mapping"
            )
        else:
            for key in ("reason_code", "action"):
                if not _is_nonempty_string(exact.get(key)):
                    errors.append(
                        f"{label}: 'exact_duplicate.{key}' must be a non-empty string"
                    )
            if not _is_nonempty_string_list(exact.get("tie_break")):
                errors.append(
                    f"{label}: 'exact_duplicate.tie_break' must be a "
                    "non-empty ordered list of column names"
                )
        conflict = policy.get("conflict_duplicate")
        if not isinstance(conflict, dict):
            errors.append(
                f"{label}: 'duplicate_policy.conflict_duplicate' must be a mapping"
            )
        else:
            for key in ("reason_code", "action"):
                if not _is_nonempty_string(conflict.get(key)):
                    errors.append(
                        f"{label}: 'conflict_duplicate.{key}' must be a "
                        "non-empty string"
                    )

    return errors


MANIFEST_REQUIRED_FIELDS = (
    "source_file_id",
    "source_family",
    "source_entity_id",
    "source_version",
    "file_type",
    "source_url",
    "retrieved_at_utc",
    "file_hash_sha256",
    "byte_size",
    "schema_version",
    "license",
    "attribution",
    "source_path",
    "run_id",
    "processing_state",
)
# Optional manifest fields, cross-checked against the contract: the
# dataset tag (F08.4) and the classified failure reason (F07.3-T01)
# join the optional operational fields; all must stay required: false.
MANIFEST_OPTIONAL_FIELDS = (
    "dataset",
    "landing_path",
    "error_message",
    "error_type",
)
MANIFEST_CONTROLLED_STATES = ("registered", "validated", "landed", "failed")


# F10.2: the neighbourhood reference & geometry Silver contract. The
# joint product pairs two named inputs on the trimmed name, so its
# columns declare BOTH 'from' (the side or stage) and, when the value
# is a rename of an upstream column, 'source' - unlike the listings
# Silver contract's source/from XOR. Only the geodesic area column
# may carry the double type.
NEIGHBOURHOOD_COLUMN_FROM_VALUES = frozenset(
    {
        "neighbourhoods_csv",
        "neighbourhood_geometry",
        "composite_key",
        "geodesic_area",
        "classification",
        "validated_listings",
        "reference_point_in_polygon",
    }
)
# 'source' is required for the two input sides, optional for the
# relaying stages (classification relays the row's own side's Bronze
# column, validated_listings relays the F09.2 validated column), and
# forbidden for the computing stages.
NEIGHBOURHOOD_FROM_SIDES = frozenset({"neighbourhoods_csv", "neighbourhood_geometry"})
NEIGHBOURHOOD_FROM_RELAYING = frozenset({"classification", "validated_listings"})
NEIGHBOURHOOD_FROM_COMPUTED = frozenset(
    {"composite_key", "geodesic_area", "reference_point_in_polygon"}
)
NEIGHBOURHOOD_COLUMN_TYPES = frozenset(
    {
        "string",
        "boolean",
        "date",
        "timestamp",
        "int",
        "long",
        "double",
        "array<string>",
    }
)
NEIGHBOURHOOD_GRAIN_KEY = ["city_id", "snapshot_date", "neighbourhood"]
NEIGHBOURHOOD_LOCATION_STATUSES = [
    "INSIDE",
    "OUTSIDE_STATED",
    "NO_COORDINATES",
    "UNKNOWN_NEIGHBOURHOOD",
]


def validate_silver_neighbourhood_contract(
    content: dict[str, Any],
    label: str = "contracts/airbnb/silver_neighbourhoods.yml",
    rules_key: str = "silver_neighbourhoods",
) -> list[str]:
    """Check the structure of the neighbourhood Silver contract (F10.2).

    The joint reference product differs from the listings Silver
    contract: two named inputs (the list and the geometry Bronze
    assets) paired on the trimmed name, rejected and location-check
    output sections, a geodesic area column carrying the only
    permitted double type, and reject-only reason codes. The checks
    mirror what src/airbnb/neighbourhoods_silver.py enforces when it
    loads the contract - the two must stay in lockstep.
    """
    try:
        rules = get_table_rules(content, rules_key)
    except TypeError as exc:
        return [f"{label}: {exc}"]

    errors: list[str] = []

    version = rules.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        errors.append(f"{label}: '{rules_key}.version' must be a positive integer")

    for key in ("table", "rejected_table", "location_check_table", "grain"):
        if not _is_nonempty_string(rules.get(key)):
            errors.append(f"{label}: '{rules_key}.{key}' must be a non-empty string")

    inputs = rules.get("inputs")
    if (
        not isinstance(inputs, dict)
        or not inputs
        or any(not _is_nonempty_string(value) for value in inputs.values())
    ):
        errors.append(
            f"{label}: '{rules_key}.inputs' must map both input names to "
            "their Bronze contracts"
        )

    primary_key = rules.get("primary_key")
    if (
        not _is_nonempty_string_list(primary_key)
        or primary_key != NEIGHBOURHOOD_GRAIN_KEY
    ):
        errors.append(
            f"{label}: '{rules_key}.primary_key' must be the grain key "
            f"{NEIGHBOURHOOD_GRAIN_KEY}"
        )

    def _column_section_errors(section_label: str, entries: Any) -> None:
        if not isinstance(entries, list) or not entries:
            errors.append(f"{label}: {section_label} must be a non-empty list")
            return
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, dict):
                errors.append(f"{label}: {section_label} entries must be mappings")
                continue
            name = entry.get("name")
            if not _is_nonempty_string(name):
                errors.append(
                    f"{label}: {section_label} entry needs a non-empty 'name'"
                )
                continue
            if name in seen:
                errors.append(
                    f"{label}: {section_label} column {name!r} is declared twice"
                )
                continue
            seen.add(name)
            column_label = f"{label}: {section_label} column {name!r}"

            derived_from = entry.get("from")
            has_source = _is_nonempty_string(entry.get("source"))
            if derived_from not in NEIGHBOURHOOD_COLUMN_FROM_VALUES:
                errors.append(
                    f"{column_label}: unknown 'from' value {derived_from!r}; "
                    "expected one of "
                    f"{sorted(NEIGHBOURHOOD_COLUMN_FROM_VALUES)}"
                )
            elif derived_from in NEIGHBOURHOOD_FROM_SIDES and not has_source:
                errors.append(
                    f"{column_label}: derives from {derived_from!r} and "
                    "needs a 'source' column name"
                )
            elif derived_from in NEIGHBOURHOOD_FROM_COMPUTED and has_source:
                errors.append(
                    f"{column_label}: is computed ({derived_from!r}) and "
                    "must not name a 'source'"
                )

            column_type = entry.get("type")
            if column_type not in NEIGHBOURHOOD_COLUMN_TYPES and not (
                isinstance(column_type, str)
                and _DECIMAL_TYPE_PATTERN.match(column_type)
            ):
                errors.append(
                    f"{column_label}: unsupported type {column_type!r}; "
                    "expected one of "
                    f"{sorted(NEIGHBOURHOOD_COLUMN_TYPES)} or decimal(p, s)"
                )

            if not isinstance(entry.get("nullable"), bool):
                errors.append(f"{column_label}: 'nullable' must be boolean")

    _column_section_errors(f"'{rules_key}.columns'", rules.get("columns"))
    _column_section_errors(
        f"'{rules_key}.rejected_columns'", rules.get("rejected_columns")
    )

    columns = rules.get("columns")
    if isinstance(columns, list) and columns:
        declared = {entry.get("name") for entry in columns if isinstance(entry, dict)}
        missing_grain = [
            name for name in NEIGHBOURHOOD_GRAIN_KEY if name not in declared
        ]
        if missing_grain:
            errors.append(
                f"{label}: '{rules_key}.columns' must declare the grain "
                f"columns; missing {missing_grain}"
            )

    reason_entries = rules.get("reason_codes")
    if not isinstance(reason_entries, list) or not reason_entries:
        errors.append(f"{label}: '{rules_key}.reason_codes' must be a non-empty list")
    else:
        seen_codes: set[str] = set()
        for entry in reason_entries:
            if not isinstance(entry, dict):
                errors.append(f"{label}: reason-code entries must be mappings")
                continue
            code = entry.get("code")
            if not _is_nonempty_string(code):
                errors.append(f"{label}: reason-code entry needs a non-empty 'code'")
                continue
            if code in seen_codes:
                errors.append(f"{label}: reason code {code!r} is declared twice")
                continue
            seen_codes.add(code)
            if entry.get("severity") != "reject":
                errors.append(
                    f"{label}: reason code {code!r} must carry severity "
                    "'reject' (this product has no warning severities)"
                )
            if not _is_nonempty_string(entry.get("rationale")):
                errors.append(
                    f"{label}: reason code {code!r} needs a non-empty 'rationale'"
                )

    location = rules.get("location_check")
    if not isinstance(location, dict) or not location:
        errors.append(
            f"{label}: '{rules_key}.location_check' must be a non-empty mapping"
        )
    else:
        if not _is_nonempty_string(location.get("input")):
            errors.append(f"{label}: 'location_check.input' must be a non-empty string")
        if location.get("warning_only") is not True:
            errors.append(
                f"{label}: 'location_check.warning_only' must be true: the "
                "location check is a warning product and must never modify "
                "the F09 tables"
            )
        statuses = location.get("statuses")
        if (
            not isinstance(statuses, list)
            or not statuses
            or any(not _is_nonempty_string(status) for status in statuses)
        ):
            errors.append(
                f"{label}: 'location_check.statuses' must be a non-empty "
                "list of non-blank strings"
            )
        elif sorted(statuses) != sorted(NEIGHBOURHOOD_LOCATION_STATUSES):
            errors.append(
                f"{label}: 'location_check.statuses' must be exactly the "
                f"implemented vocabulary {NEIGHBOURHOOD_LOCATION_STATUSES}"
            )
        if not _is_nonempty_string(location.get("precedence")):
            errors.append(
                f"{label}: 'location_check.precedence' must be a non-empty string"
            )
        _column_section_errors("'location_check.columns'", location.get("columns"))

    return errors


def validate_source_manifest_contract(
    content: dict[str, Any],
    label: str = "contracts/ops/source_file_manifest.yml",
) -> list[str]:
    """Check the states, transitions, file types and fields of the manifest contract."""
    errors: list[str] = []

    states = content.get("states")
    if not _is_nonempty_string_list(states):
        errors.append(f"{label}: 'states' must be a non-empty list of strings")
        states = []
    else:
        for state in MANIFEST_CONTROLLED_STATES:
            if state not in states:
                errors.append(
                    f"{label}: 'states' must contain the controlled state {state!r}"
                )

    transitions = content.get("valid_transitions")
    if not isinstance(transitions, dict) or len(transitions) == 0:
        errors.append(f"{label}: 'valid_transitions' must be a non-empty mapping")
    else:
        for from_state, to_states in transitions.items():
            if from_state not in states:
                errors.append(
                    f"{label}: 'valid_transitions' key {from_state!r} is not a known state"
                )
            if not isinstance(to_states, list):
                errors.append(
                    f"{label}: 'valid_transitions.{from_state}' must be a list of states"
                )
                continue
            for to_state in to_states:
                if to_state not in states:
                    errors.append(
                        f"{label}: 'valid_transitions.{from_state}' names unknown "
                        f"state {to_state!r}"
                    )

    if not _is_nonempty_string_list(content.get("supported_file_types")):
        errors.append(
            f"{label}: 'supported_file_types' must be a non-empty list of strings"
        )

    max_byte_size = content.get("max_byte_size")
    if (
        isinstance(max_byte_size, bool)
        or not isinstance(max_byte_size, int)
        or max_byte_size <= 0
    ):
        errors.append(f"{label}: 'max_byte_size' must be a positive integer")

    fields = content.get("fields")
    if not isinstance(fields, dict) or len(fields) == 0:
        errors.append(f"{label}: 'fields' must be a non-empty mapping")
        return errors

    for field in MANIFEST_REQUIRED_FIELDS:
        entry = fields.get(field)
        if not isinstance(entry, dict):
            errors.append(f"{label}: 'fields.{field}' must be a mapping")
            continue
        if entry.get("required") is not True:
            errors.append(f"{label}: 'fields.{field}.required' must be true")
        if not _is_nonempty_string(entry.get("type")):
            errors.append(f"{label}: 'fields.{field}.type' must be a non-empty string")

    for field in MANIFEST_OPTIONAL_FIELDS:
        entry = fields.get(field)
        if not isinstance(entry, dict):
            errors.append(f"{label}: 'fields.{field}' must be a mapping")
            continue
        if entry.get("required") is not False:
            errors.append(f"{label}: 'fields.{field}.required' must be false")
        if not _is_nonempty_string(entry.get("type")):
            errors.append(f"{label}: 'fields.{field}.type' must be a non-empty string")

    return errors


VALIDATORS = {
    "project": validate_project_config,
    "city_registry": validate_city_registry,
    "bronze_contract": validate_bronze_contract,
    "silver_contract": validate_silver_contract,
    "silver_validation_contract": validate_silver_validation_contract,
    "silver_neighbourhood_contract": validate_silver_neighbourhood_contract,
    "source_manifest_contract": validate_source_manifest_contract,
}


def validate_config_files(repo_root: str | Path | None = None) -> None:
    """Validate every populated configuration and contract file.

    Raises ValueError listing every problem found, with each message naming
    the file and the missing or invalid key. Runs without Spark, Databricks,
    production tables or credentials.
    """
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    errors: list[str] = []
    parsed_by_kind: dict[str, dict[str, Any]] = {}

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

        if kind in ("project", "city_registry"):
            parsed_by_kind[kind] = content

        if kind == "bronze_contract":
            errors.extend(
                validate_bronze_contract(
                    content, label, rules_key=BRONZE_CONTRACT_RULES_KEYS[rel_path]
                )
            )
        elif kind == "silver_contract":
            errors.extend(
                validate_silver_contract(
                    content, label, rules_key=SILVER_CONTRACT_RULES_KEYS[rel_path]
                )
            )
        else:
            errors.extend(VALIDATORS[kind](content, label))

    if "project" in parsed_by_kind and "city_registry" in parsed_by_kind:
        errors.extend(
            validate_source_city_registration(
                parsed_by_kind["project"], parsed_by_kind["city_registry"]
            )
        )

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
