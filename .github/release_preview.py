"""What a waiting release would put into production, as Markdown.

Usage: release_preview.py <commit in production, or ""> <commit to release> <new|all>
Compares two commits of this repo and reads nothing from Databricks.
"""

import re
import subprocess
import sys

# The same paths start release.yml.
AREAS = {
    "src/": "Pipeline code",
    "config/": "Settings and cities",
    "contracts/": "Data rules (contracts)",
    "dbt/": "Gold tables (dbt)",
    "dashboards/": "Dashboard",
    "databricks.yml": "Databricks job",
    ".github/workflows/release.yml": "Release workflow",
}
# A change here reaches an already loaded city only with `cities: all`.
RULES = ("src/", "contracts/", "config/")
REGISTRY = "config/city_registry.yml"


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True
    ).stdout


def enabled_cities(registry: str, flag: str = "enabled") -> set[str]:
    entries = re.split(r"^\s*- city_id:\s*", registry, flags=re.MULTILINE)[1:]
    return {
        entry.split()[0]
        for entry in entries
        if re.search(rf"^\s*{flag}:\s*true\b", entry, re.MULTILINE)
    }


def pull_requests(log: str) -> list[str]:
    """One line per merge: number and title. Other commits keep their subject."""
    lines = []
    for record in filter(None, (part.strip() for part in log.split("\0"))):
        subject, _, body = record.partition("\n")
        merge = re.match(r"Merge pull request #(\d+)", subject)
        title = body.strip().split("\n")[0]
        lines.append(f"#{merge[1]} {title}".strip() if merge else subject)
    return lines


def render(
    prs, files, before: set[str], after: set[str], cities: str, stops=()
) -> str:
    out = ["## Waiting for your approval: what this release changes", ""]
    out += [f"- {pr}" for pr in prs] or ["- No new code since the last deploy."]
    out += ["", "| Area | Files changed |", "| --- | --- |"]
    for path, name in AREAS.items():
        if count := sum(file.startswith(path) for file in files):
            out.append(f"| {name} | {count} |")
    added, removed = sorted(after - before), sorted(before - after)
    out += [
        "",
        f"**Cities switched on:** {', '.join(added) or 'none'}",
        f"**Cities switched off:** {', '.join(removed) or 'none'}",
        f"**Cities after this release:** {len(after)}",
        f"**This run loads:** {'every city again' if cities == 'all' else 'only cities with new files'}",
    ]
    rules = [f for f in files if f.startswith(RULES) and f != REGISTRY]
    if rules and cities != "all":
        out.append(
            "**Note:** pipeline code or data rules changed. Cities already loaded "
            "keep their old Silver data until a run with `cities: all`."
        )
    if added:
        out.append("**Before you approve:** upload the zips of the new cities.")
    if stops:
        out.append(
            f"**Stops switched on:** {', '.join(sorted(stops))}. "
            "Before you approve, upload their `-stops.zip` files."
        )
    # Markdown needs a blank line between the bold lines to keep them apart.
    return "\n".join(line + "\n" if line.startswith("**") else line for line in out)


def main(base: str, head: str, cities: str) -> None:
    if not base:
        print("## Waiting for your approval: first release")
        print("\nNo earlier deploy was found, so everything counts as new.")
        return
    span = f"{base}..{head}"
    paths = ["--", *AREAS]
    log = git("log", "--first-parent", "--format=%s%n%b%x00", span, *paths)
    files = git("diff", "--name-only", base, head, *paths).split()
    old, new = (git("show", f"{ref}:{REGISTRY}") for ref in (base, head))
    before, after = enabled_cities(old), enabled_cities(new)
    stops = enabled_cities(new, "stops") - enabled_cities(old, "stops")
    print(render(pull_requests(log), files, before, after, cities, stops))
    print(f"\nCompared with the last deployed commit, `{base[:7]}`.")


if __name__ == "__main__":
    main(*sys.argv[1:])
