import importlib.util

import yaml

from src.common.environment import repo_root

SCRIPT = repo_root() / ".github/release_preview.py"
spec = importlib.util.spec_from_file_location("release_preview", SCRIPT)
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)

REGISTRY = """
cities:
  - city_id: toronto
    enabled: true
  - city_id: berlin
    enabled: false
"""


def test_only_switched_on_cities_count():
    assert preview.enabled_cities(REGISTRY) == {"toronto"}


def test_the_real_registry_is_read_like_yaml():
    text = (repo_root() / "config/city_registry.yml").read_text()
    expected = {c["city_id"] for c in yaml.safe_load(text)["cities"] if c["enabled"]}
    assert preview.enabled_cities(text) == expected


def test_switched_on_stops_ask_for_their_zip():
    text = preview.render([], [], {"a"}, {"a"}, "new", {"a"})
    assert "**Stops switched on:** a" in text and "-stops.zip" in text
    assert preview.enabled_cities(REGISTRY, "stops") == set()


def test_a_merge_shows_its_number_and_title():
    log = "Merge pull request #82 from x/y\n\nFix Berlin\nmore\0\nDirect commit\n\0"
    assert preview.pull_requests(log) == ["#82 Fix Berlin", "Direct commit"]


def test_new_cities_and_changed_rules_are_named():
    files = ["src/pipeline.py", "config/city_registry.yml"]
    text = preview.render(["#1 x"], files, {"toronto"}, {"toronto", "berlin"}, "new")
    assert "**Cities switched on:** berlin" in text
    assert "upload the zips" in text
    assert "`cities: all`" in text


def test_a_city_switch_alone_needs_no_full_run():
    files = ["config/city_registry.yml"]
    assert "Note:" not in preview.render([], files, set(), {"berlin"}, "new")


def test_the_preview_covers_every_path_that_starts_a_release():
    workflow = yaml.safe_load(
        (repo_root() / ".github/workflows/release.yml").read_text()
    )
    paths = workflow[True]["push"]["paths"]  # YAML reads the key `on` as True.
    assert {path.removesuffix("**") for path in paths} == set(preview.AREAS)


def test_the_preview_job_has_no_production_login():
    workflow = yaml.safe_load(
        (repo_root() / ".github/workflows/release.yml").read_text()
    )
    job = workflow["jobs"]["preview"]
    assert "environment" not in job and "secrets." not in str(job)
    assert workflow["jobs"]["release"]["environment"] == "production"


def test_a_first_release_does_not_crash(capsys):
    preview.main("", "HEAD", "new")
    assert "first release" in capsys.readouterr().out


def test_the_preview_looks_for_a_step_that_exists():
    text = (repo_root() / ".github/workflows/release.yml").read_text()
    steps = yaml.safe_load(text)["jobs"]["release"]["steps"]
    assert "Deploy the job" in [step["name"] for step in steps]
