"""User-run local launcher: start the API, check readiness, then open the app."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8800'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ready():
    try:
        with OPENER.open(BASE + '/health', timeout=1) as response:
            health = json.load(response)
        if health.get('service') != 'AI Financial Advisor API':
            return False
        with OPENER.open(BASE + '/app/', timeout=2) as response:
            return response.status == 200 and b'<html' in response.read().lower()
    except (OSError, ValueError):
        return False


def main():
    if ready():
        print('Advisor is ready. Opening Halo...')
        webbrowser.open(BASE + '/app/')
        return 0
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(('127.0.0.1', 8800)) == 0:
            print('Port 8800 is occupied, but Advisor is not ready. No process was stopped.')
            return 1
    logs = Path(tempfile.gettempdir()) / 'advisor-local'
    logs.mkdir(exist_ok=True)
    log = logs / 'server.log'
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    env = os.environ.copy()
    dotenv = ROOT / '.env'
    if 'APP_ENV' not in env and not (dotenv.is_file() and 'APP_ENV=' in dotenv.read_text(encoding='utf-8', errors='ignore')):
        env['APP_ENV'] = 'development'       # local launcher: explicit, so the "APP_ENV not set" warning stays quiet
    with log.open('ab') as output:
        process = subprocess.Popen(
            [sys.executable, '-u', '-m', 'uvicorn', 'backend.main:app',
             '--host', '127.0.0.1', '--port', '8800', '--no-proxy-headers'],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
            creationflags=flags, close_fds=True, env=env,
        )
    print('Starting Advisor...')
    for _ in range(45):
        if ready():
            print('Advisor is ready. Opening Halo...')
            webbrowser.open(BASE + '/app/')
            return 0
        if process.poll() is not None:
            break
        time.sleep(1)
    print(f'Advisor did not become ready. Server log: {log}')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
