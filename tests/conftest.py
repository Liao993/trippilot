import os
import sys
import time

# Spark workers must use the same Python as the tests.
os.environ["PYSPARK_PYTHON"] = sys.executable
# Databricks and CI run in UTC; Spark returns timestamps in the local zone.
os.environ["TZ"] = "UTC"
time.tzset()


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "databricks_only: needs SQL functions that only Databricks has, "
        "so `just check` leaves it out",
    )
