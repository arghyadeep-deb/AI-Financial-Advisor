"""Offline scanner boundary. Adapters must enforce the supplied wall deadline.

The fake is for synthetic fixtures only; it is never a malware certification.
No missing, malformed, late or exceptional verdict authorizes extraction.
"""
from dataclasses import dataclass
from time import monotonic
from typing import Protocol


@dataclass(frozen=True)
class Verdict:
    clean: bool


class Scanner(Protocol):
    def scan(self, content: bytes, *, timeout_seconds: float) -> Verdict: ...


class SyntheticScanner:
    def scan(self, content, *, timeout_seconds):
        return Verdict(b'EICAR' not in content and b'\x00' not in content)


def check(content, scanner, *, max_bytes, timeout_seconds, clock=monotonic):
    if type(max_bytes) is not int or max_bytes <= 0 or not 0 < timeout_seconds <= 300:
        raise ValueError('Invalid scan limits')
    if not content or len(content) > max_bytes:
        return 'file_too_large'
    if scanner is None:
        return 'scanner_unavailable'
    started = clock()
    try:
        result = scanner.scan(content, timeout_seconds=timeout_seconds)
        if clock() - started >= timeout_seconds:
            return 'scanner_timeout'
        if not isinstance(result, Verdict) or type(result.clean) is not bool:
            return 'scanner_unavailable'
        return None if result.clean else 'quarantined_scan'
    except Exception:
        return 'scanner_unavailable'
