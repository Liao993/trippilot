"""Run dbt locally with the robot account's Databricks login.

Usage: ``python -m src.common.dbt_run <dbt args>`` (or ``just dbt <dbt args>``).

The Databricks SDK reads the login profile from ~/.databrickscfg. The values
go to the dbt process as environment variables only: nothing is printed or
written, and the repo holds no address, ID or secret.
"""

import os
import sys

from src.common.environment import repo_root

DEFAULT_PROFILE = "trippilot-dev"


def dbt_environment(config, warehouse_ids: list[str]) -> dict[str, str]:
    """Build the variables dbt/profiles.yml expects from an SDK config."""
    if not (config.host and config.client_id and config.client_secret):
        raise SystemExit(
            "The Databricks profile needs host, client_id and client_secret."
        )
    if len(warehouse_ids) != 1:
        raise SystemExit(
            f"Expected exactly one SQL warehouse, found {len(warehouse_ids)}."
        )
    return {
        "DBT_HOST": config.host.removeprefix("https://").rstrip("/"),
        "DBT_HTTP_PATH": f"/sql/1.0/warehouses/{warehouse_ids[0]}",
        "DBT_CLIENT_ID": config.client_id,
        # dbt keeps DBT_ENV_SECRET_ variables out of its logs.
        "DBT_ENV_SECRET_CLIENT_SECRET": config.client_secret,
    }


def main(args: list[str]) -> None:
    # Both installed with dbt-databricks (requirements-dbt.txt).
    import certifi
    from databricks.sdk import WorkspaceClient

    profile = os.environ.get("DATABRICKS_CONFIG_PROFILE", DEFAULT_PROFILE)
    client = WorkspaceClient(profile=profile)
    env = dbt_environment(client.config, [w.id for w in client.warehouses.list()])
    dbt_dir = str(repo_root() / "dbt")
    os.chdir(dbt_dir)
    # The python.org Python on macOS has no CA bundle, and the SQL connector
    # then retries silently for many minutes.
    ca = {"SSL_CERT_FILE": certifi.where()}
    os.execvpe("dbt", ["dbt", *args], {**ca, **os.environ, **env})


if __name__ == "__main__":
    main(sys.argv[1:])
