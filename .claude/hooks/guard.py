"""PreToolUse hook: block secret files, production commands, table drops and pushes to main.

Reads the tool call as JSON on stdin. Exit code 2 blocks it.
shortcut: matches the command text, so a harmless mention (a grep for "drop table")
is blocked too, and a command built at run time gets through. The real limit on
Databricks is that sp-dev has no rights on official data.
"""

import json
import re
import subprocess
import sys

SECRET_PATH = re.compile(
    r"(\.databrickscfg|(^|/)\.env(\.(?!example)[\w.-]+)?$|\.pem$|(^|/)id_(rsa|ed25519)$)"
)

COMMAND_RULES = [
    (
        r"\.databrickscfg|(^|[\s/='\"<])\.env(\.(?!example)\w+)?($|[\s'\";|&)])",
        "secret file",
    ),
    (
        r"\bdatabricks\s+(auth\s+(login|token|env)|configure)\b",
        "login or token command",
    ),
    (
        r"\b(dbt|databricks)\b[^;&|\n]*\s(--target|-t)[=\s]+(dev|prod)\b",
        "production target",
    ),
    (r"pending_deployments|deployment_protection_rule", "release approval"),
    (
        r"\bgh\s+api\b(?=[^;&|\n]*\s(-X|--method|-f|-F|--input)\b)[^;&|\n]*/environments\b",
        "release environment change",
    ),
    (
        r"\b(drop\s+(table|schema|catalog|database|view|volume)|truncate\s+table)\b",
        "drop",
    ),
    (r"\bdatabricks\s+(tables|schemas|catalogs|volumes)\s+delete\b", "drop"),
    (r"\bgit\b[^;&|\n]*\bpush\b[^;&|\n]*\s(--force\S*|-f)\b", "force push"),
    (
        r"\bgit\b[^;&|\n]*\bpush\b[^;&|\n]*(\s|:)\+?(refs/heads/)?main($|[\s'\";|&)])",
        "push to main",
    ),
]


def current_branch(cwd: str) -> str:
    result = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip()


def reason_to_block(tool: str, tool_input: dict, branch: str) -> str | None:
    if tool == "Bash":
        command = tool_input.get("command", "")
        for pattern, reason in COMMAND_RULES:
            if re.search(pattern, command, re.IGNORECASE):
                return reason
        if branch == "main" and re.search(r"\bgit\b[^;&|\n]*\bpush\b", command):
            return "push to main"
        return None
    for key in ("file_path", "notebook_path", "path", "glob"):
        if SECRET_PATH.search(str(tool_input.get(key, ""))):
            return "secret file"
    return None


def main() -> None:
    call = json.load(sys.stdin)
    reason = reason_to_block(
        call.get("tool_name", ""),
        call.get("tool_input", {}),
        current_branch(call.get("cwd") or "."),
    )
    if reason:
        print(f"Blocked by the project hook: {reason}.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
