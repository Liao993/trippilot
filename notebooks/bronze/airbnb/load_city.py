# Databricks notebook source
# Loads one city snapshot from the raw volume into Bronze.
import sys
from pathlib import Path

ROOT = next(
    p
    for p in [Path.cwd().resolve(), *Path.cwd().resolve().parents]
    if (p / "src").is_dir()
)
sys.path.insert(0, str(ROOT))

from src.airbnb.loader import load_city

dbutils.widgets.dropdown("run_mode", "test", ["test", "live"])
dbutils.widgets.text("city_id", "toronto")
dbutils.widgets.text("snapshot_date", "")

load_city(
    spark,
    dbutils.widgets.get("city_id").strip(),
    run_mode=dbutils.widgets.get("run_mode"),
    snapshot_date=dbutils.widgets.get("snapshot_date").strip() or None,
)
