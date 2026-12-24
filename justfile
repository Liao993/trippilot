# One name for all checks: you, the coding agents and CI run `just check`.
export PATH := justfile_directory() / ".venv/bin:" + env_var("PATH")

# Spark needs Java 21; this is where Homebrew puts it.
export JAVA_HOME := env_var_or_default("JAVA_HOME", "/opt/homebrew/opt/openjdk@21")

# Create the venv and install everything.
setup:
    python3.11 -m venv .venv
    .venv/bin/pip install -r requirements.txt -r requirements-dbt.txt

# Style, config, notebooks, tests (with local Spark) and an offline dbt parse.
check:
    ruff check src tests
    ruff format --check src tests
    python -m src.quality.config_validation
    python -m src.quality.notebook_validation
    python -m pytest tests -q -m "not databricks_only"
    cd dbt && DBT_HOST=example.invalid DBT_HTTP_PATH=/dummy DBT_CLIENT_ID=dummy DBT_ENV_SECRET_CLIENT_SECRET=dummy dbt parse --target test

# Run dbt against the sandbox, e.g. `just dbt run --select dim_neighbourhood`.
dbt *args:
    python -m src.common.dbt_run {{args}}
