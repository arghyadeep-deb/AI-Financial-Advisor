"""AMFI daily NAV file (NAVAll.txt): parse, cache and look up mutual fund NAVs.

AMFI publishes the latest NAV of every Indian mutual fund scheme as one free,
public, semicolon-separated text file. No key and no sign-in are needed.

    Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date

Lines that are not data (the header, scheme-category headings, fund-house
names, blank lines) are skipped. A NAV that is not a positive number (AMFI
writes ``N.A.`` for some schemes) is skipped too: a missing NAV stays missing.

The live download is off unless ``config.amfi_nav_active`` (AMFI_NAV_ENABLED and
the pilot preview switch). Tests never download: they give the cache a fetcher
that reads a local fixture.
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

# The commonly published address of the file. AMFI_NAV_URL in config can point elsewhere on AMFI's own
# hosts if AMFI moves it; download() refuses any other host.
AMFI_NAV_URL = 'https://www.amfiindia.com/spages/NAVAll.txt'
# The download happens while a page waits, so keep it short; a slow or failed download falls back.
TIMEOUT_SECONDS = 5
MAX_BYTES = 20 * 1024 * 1024
# After a failed download, wait this long before trying again.
RETRY_AFTER_FAILURE_SECONDS = 30 * 60

SCHEME_CODE = re.compile(r'^\d{1,7}$')
ISIN = re.compile(r'^IN[A-Z0-9]{9}\d$')


def normalise_fund_code(value: str) -> str | None:
    """An AMFI scheme code (digits) or an Indian ISIN, upper-cased; None if neither."""
    text = (value or '').strip().upper()
    if SCHEME_CODE.match(text):
        return str(int(text))
    if ISIN.match(text):
        return text
    return None


@dataclass(frozen=True)
class NavQuote:
    scheme_code: str
    scheme_name: str
    isins: tuple[str, ...]
    nav: Decimal
    nav_date: date


def name_key(name: str) -> str:
    """Key for an exact scheme-name match: case and repeated spaces ignored, nothing else."""
    return 'name:' + ' '.join((name or '').split()).casefold()


def _isin(text: str) -> str | None:
    text = text.strip().upper()
    return text if ISIN.match(text) else None


def parse_nav_all(text: str) -> dict[str, NavQuote]:
    """Index of NAVs keyed by scheme code, by each ISIN of the scheme and by ``name_key(scheme name)``.

    A scheme name that appears under more than one scheme code is ambiguous and left out of the
    name keys, so a name match never picks one of two funds at random.
    """
    index: dict[str, NavQuote] = {}
    names: dict[str, NavQuote | None] = {}
    for raw in text.splitlines():
        parts = [p.strip() for p in raw.split(';')]
        if len(parts) < 6 or not SCHEME_CODE.match(parts[0]):
            continue
        name = ';'.join(parts[3:-2]).strip()
        try:
            nav = Decimal(parts[-2].replace(',', ''))
            nav_date = datetime.strptime(parts[-1], '%d-%b-%Y').date()
        except (InvalidOperation, ValueError):
            continue
        if not nav.is_finite() or nav <= 0 or not name:
            continue
        isins = tuple(i for i in (_isin(parts[1]), _isin(parts[2])) if i)
        quote = NavQuote(scheme_code=str(int(parts[0])), scheme_name=name, isins=isins, nav=nav, nav_date=nav_date)
        index[quote.scheme_code] = quote
        for isin in isins:
            index[isin] = quote
        key = name_key(name)
        seen = names.get(key, quote)
        names[key] = quote if seen is not None and seen.scheme_code == quote.scheme_code else None
    index.update({key: quote for key, quote in names.items() if quote is not None})
    return index


def _amfi_url(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or '').lower()
    return parts.scheme == 'https' and (host == 'amfiindia.com' or host.endswith('.amfiindia.com'))


def download(url: str | None = None) -> str:
    """Fetch the NAV file server-side, bounded in time and size, from AMFI's own hosts only."""
    import httpx
    from backend.core.config import config
    url = url or getattr(config, 'AMFI_NAV_URL', None) or AMFI_NAV_URL
    chunks, size = [], 0

    def amfi_only(request):  # checked before every request, redirects included
        if not _amfi_url(str(request.url)):
            raise ValueError('NAV file address is not on AMFI\'s own site')
    with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=True, max_redirects=3,
                      event_hooks={'request': [amfi_only]}) as client:
        with client.stream('GET', url, headers={'User-Agent': 'advisor-nav-reader/1.0'}) as response:
            if not _amfi_url(str(response.url)):
                raise ValueError('NAV file redirected away from AMFI')
            response.raise_for_status()
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError('NAV file larger than expected')
                chunks.append(chunk)
    return b''.join(chunks).decode('utf-8', errors='replace')


class AmfiNavCache:
    """Process-wide cache of the parsed NAV file, refreshed at most every ``refresh_seconds``."""

    def __init__(self, fetcher=None, *, refresh_seconds: int = 12 * 3600, clock=time.time):
        # Looked up at call time, so a test that replaces download() is never bypassed.
        self._fetcher = fetcher or (lambda: download())
        self._refresh = refresh_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._index: dict[str, NavQuote] = {}
        self._fetched_at: float | None = None
        self._failed_at: float | None = None

    def _due(self, now: float) -> bool:
        if self._failed_at is not None and now - self._failed_at < RETRY_AFTER_FAILURE_SECONDS:
            return False
        return self._fetched_at is None or now - self._fetched_at >= self._refresh

    def index(self) -> tuple[dict[str, NavQuote], datetime | None, str]:
        """(index, fetched_at UTC, state) where state is 'ok', 'stale' or 'unavailable'."""
        with self._lock:
            now = self._clock()
            if self._due(now):
                try:
                    parsed = parse_nav_all(self._fetcher())
                    if not parsed:
                        raise ValueError('NAV file had no usable rows')
                    self._index, self._fetched_at, self._failed_at = parsed, now, None
                except Exception:  # network, HTTP or format failure: keep the last good copy
                    self._failed_at = now
            fetched = None if self._fetched_at is None else datetime.fromtimestamp(self._fetched_at, timezone.utc)
            if not self._index:
                return {}, None, 'unavailable'
            return self._index, fetched, 'stale' if self._failed_at is not None else 'ok'

    def lookup(self, code: str) -> NavQuote | None:
        key = normalise_fund_code(code)
        index, _, _ = self.index()
        return index.get(key) if key else None
