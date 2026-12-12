"""The pilot env helper and the ignore rules that keep its output out of images and git."""
import json
from pathlib import Path

from cryptography.fernet import Fernet

from deployment.make_pilot_env import main

ROOT = Path(__file__).resolve().parents[2]


def test_generates_usable_values_once_and_prints_none_of_them(tmp_path, capsys):
    path = tmp_path / "pilot.env"
    assert main([str(path)]) == 0
    values = dict(line.split("=", 1) for line in path.read_text().splitlines())
    keys = json.loads(values["STORAGE_KEYS_JSON"].strip("'"))
    Fernet(keys[values["STORAGE_ACTIVE_KEY"]].encode())
    assert len(values["SECRET_KEY"]) >= 32 and values["POSTGRES_PASSWORD"].isalnum()
    printed = capsys.readouterr().out
    assert values["SECRET_KEY"] not in printed and values["POSTGRES_PASSWORD"] not in printed
    before = path.read_text()
    assert main([str(path)]) == 1 and path.read_text() == before


def test_secret_files_are_excluded_from_images_and_git():
    for name in (".dockerignore", ".gitignore"):
        assert "*.env" in (ROOT / name).read_text().splitlines()


def test_pilot_stack_runs_the_operations_tick():
    import yaml
    services = yaml.safe_load((ROOT / "docker-compose.pilot.yml").read_text())["services"]
    tick = services["operations"]
    assert "backend.workers.operations" in " ".join(tick["command"])
    assert tick["environment"] == services["app"]["environment"] and "ports" not in tick
