import shutil
import subprocess

from src.common.environment import repo_root


def test_the_public_log_hides_addresses_ids_and_emails():
    private = [
        "https://dbc-1a2b3c4d-5e6f.cloud.databricks.com/?o=123456789012345",
        "dbc-1a2b3c4d-5e6f.cloud.databricks.com",
        "someone@example.com",
        "11111111-2222-3333-4444-555555555555",
        "0123456789abcdef",
        "123456789012345",
    ]
    masked = subprocess.run(
        [shutil.which("sed"), "-E", "-f", str(repo_root() / ".github/mask.sed")],
        input="Error: PERMISSION_DENIED for " + " ".join(private),
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert "Error: PERMISSION_DENIED" in masked
    for value in private:
        assert value not in masked
