"""The Render setup stays consistent with the app. It cannot prove Render accepts it."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_blueprint_is_free_tier_external_database_and_never_auto_deploys():
    blueprint = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))
    service, = blueprint["services"]
    assert service["type"] == "web" and service["plan"] == "free" and service["autoDeployTrigger"] == "off"
    assert "databases" not in blueprint and "disk" not in service      # no Render Postgres, no paid disk
    env = {entry["key"]: entry for entry in service["envVars"]}
    assert env["SIGNUP_INVITE_ONLY"]["value"] == "true"
    for secret in ("DATABASE_URL", "STORAGE_KEYS_JSON", "SIGNUP_ALLOWED_EMAILS"):
        assert env[secret] == {"key": secret, "sync": False}
    assert env["DATABASE_SSLMODE"]["value"] == "require"
    assert env["OPERATIONS_IN_PROCESS"]["value"] == "true"
    assert env["PRIVATE_STORAGE_ROOT"]["value"].startswith("/tmp/")
    assert env["SUPPRESSION_JOURNAL"]["value"].startswith("/tmp/")
    assert env["SOURCE_RETENTION_DAYS"]["value"] == "30"
    assert (ROOT / service["dockerCommand"].split()[-1]).is_file()


def test_start_script_runs_no_background_worker():
    script = (ROOT / "deployment" / "render_start.sh").read_text(encoding="utf-8")
    assert "workers.operations" not in script and "&" not in script.replace("&&", "")


def test_start_script_has_unix_line_endings():
    assert b"\r" not in (ROOT / "deployment" / "render_start.sh").read_bytes()


@pytest.mark.parametrize("given", ["postgres://u:p@h:5432/d", "postgresql://u:p@h:5432/d",
                                   "postgresql+psycopg://u:p@h:5432/d"])
def test_hosted_database_addresses_use_the_installed_driver(given):
    printed = subprocess.run(
        [sys.executable, "-c", "from backend.core.config import config; print(config.DATABASE_URL)"],
        cwd=ROOT, env={**os.environ, "DATABASE_URL": given}, capture_output=True, text=True, check=True)
    assert printed.stdout.strip().splitlines()[-1] == "postgresql+psycopg://u:p@h:5432/d"
