"""Bounded, credential-free subprocess. OS sandbox remains a real-data release gate."""
import json
import os
from pathlib import Path
import subprocess
import sys
from backend.core.config import config


def extract(content, *, scanner_available=True, scanner=None):
    if not scanner_available:
        return {'ok': False, 'error_code': 'scanner_unavailable'}
    if len(content) > config.STATEMENT_MAX_BYTES:
        return {'ok': False, 'error_code': 'file_too_large'}
    from backend.finance.scanner import check, SyntheticScanner
    from time import monotonic
    started = monotonic()
    error = check(content, scanner if scanner is not None else SyntheticScanner(),
                  max_bytes=config.STATEMENT_MAX_BYTES,
                  timeout_seconds=config.STATEMENT_TIMEOUT_SECONDS)
    if error:
        return {'ok': False, 'error_code': error}
    remaining = config.STATEMENT_TIMEOUT_SECONDS - (monotonic() - started)
    if remaining <= 0:
        return {'ok': False, 'error_code': 'scanner_timeout'}
    # No inherited provider keys, PYTHONPATH, shell or user-controlled executable.
    env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if k in os.environ}
    try:
        result = subprocess.run([sys.executable, '-I', str(Path(__file__).with_name('parser_process.py')),
            str(config.STATEMENT_MAX_BYTES), str(config.STATEMENT_MAX_ROWS)], input=content,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
            timeout=remaining, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        # Output is bounded by the input/row cap and this fixed parser's schema.
        if len(result.stdout) > config.STATEMENT_MAX_BYTES * 10:
            return {'ok': False, 'error_code': 'parser_output_limit'}
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error_code': 'parser_timeout'}
    except (OSError, subprocess.CalledProcessError, ValueError):
        return {'ok': False, 'error_code': 'scanner_unavailable'}


def extract_pdf(content):
    """Rows from a text-PDF statement, read in the same bounded, network-free child as CSV/text.

    The PDF itself is never stored: the caller turns the rows into the canonical text, which then goes
    through the usual safety check and background job like any mapped CSV.
    """
    if not content:
        return {'ok': False, 'error_code': 'pdf_unreadable'}
    if len(content) > config.STATEMENT_MAX_BYTES:
        return {'ok': False, 'error_code': 'file_too_large'}
    env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if k in os.environ}
    try:
        result = subprocess.run([sys.executable, '-I', str(Path(__file__).with_name('parser_process.py')),
            str(config.STATEMENT_MAX_BYTES), str(config.STATEMENT_MAX_ROWS), 'pdf', str(config.STATEMENT_MAX_PAGES)],
            input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
            timeout=config.STATEMENT_TIMEOUT_SECONDS, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if len(result.stdout) > config.STATEMENT_MAX_BYTES * 10:
            return {'ok': False, 'error_code': 'parser_output_limit'}
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error_code': 'parser_timeout'}
    except (OSError, subprocess.CalledProcessError, ValueError):
        return {'ok': False, 'error_code': 'parser_failure'}
