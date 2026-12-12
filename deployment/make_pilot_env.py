"""Write pilot.env with fresh random secrets for docker-compose.pilot.yml.

Values go to the file only, never to the screen. An existing file is never replaced:
losing STORAGE_KEYS_JSON makes every stored upload and export unreadable.
"""
import base64
import json
import os
import secrets
import sys
from pathlib import Path


def build(origin: str = "http://localhost:8000") -> str:
    key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()  # a Fernet key
    values = {
        "SECRET_KEY": secrets.token_urlsafe(48),
        "POSTGRES_PASSWORD": secrets.token_hex(24),  # hex: safe inside the database URL
        "CORS_ORIGINS": origin,
        "FRONTEND_URL": origin,
        "STORAGE_KEYS_JSON": "'" + json.dumps({"k1": key}) + "'",
        "STORAGE_ACTIVE_KEY": "k1",
    }
    return "".join(f"{name}={value}\n" for name, value in values.items())


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    path = Path(args[0] if args else "pilot.env")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print(f"{path} already exists. Nothing changed.")
        return 1
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(build())
    print(f"Wrote {path}. Keep a private copy: without it stored files cannot be read.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
