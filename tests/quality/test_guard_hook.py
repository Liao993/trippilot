import json
import subprocess
import sys

import pytest

from src.common.environment import repo_root

HOOK = repo_root() / ".claude" / "hooks" / "guard.py"


def _run(tool, tool_input, cwd):
    call = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)}
    return subprocess.run(
        [sys.executable, str(HOOK)],
        check=False,
        input=json.dumps(call),
        capture_output=True,
        text=True,
    ).returncode


def _bash(command, cwd):
    return _run("Bash", {"command": command}, cwd)


@pytest.mark.parametrize(
    "command",
    [
        "cat ~/.databrickscfg",
        "source .env",
        "cat .env.local",
        "databricks auth token -p x",
        "just dbt run --target dev",
        "databricks bundle deploy -t prod",
        'databricks api post /x --json \'{"statement":"DROP TABLE a.b"}\'',
        "databricks tables delete a.b.c",
        "git push origin main",
        "git push origin HEAD:main",
        "git push --force origin feature",
        "git -C repo push -f",
        "gh api repos/o/r/actions/runs/1/pending_deployments -f state=approved",
        "gh api repos/o/r/actions/runs/1/deployment_protection_rule --input x.json",
        "gh api -X PUT repos/o/r/environments/production",
        "gh api repos/o/r/environments/production --method DELETE",
    ],
)
def test_blocks(command, tmp_path):
    assert _bash(command, tmp_path) == 2


@pytest.mark.parametrize(
    "command",
    [
        "just check",
        "just dbt run --select dim_neighbourhood",
        "git push -u origin fix/main-page",
        "cat .env.example",
        "python -c 'import os; os.environ'",
    ],
)
def test_allows(command, tmp_path):
    assert _bash(command, tmp_path) == 0


@pytest.mark.parametrize("path", ["/a/.env", "/home/x/.databrickscfg", "k/key.pem"])
def test_blocks_secret_file_edits(path, tmp_path):
    assert _run("Edit", {"file_path": path}, tmp_path) == 2


def test_allows_normal_file_edits(tmp_path):
    assert _run("Edit", {"file_path": "/a/src/environment.py"}, tmp_path) == 0


def test_blocks_plain_push_while_on_main(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    assert _bash("git push", tmp_path) == 2
