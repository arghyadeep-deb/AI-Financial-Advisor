# Statement parser isolation: what is enforced today

2026-11-15. Synthetic CSV/text only. This is a bounded subprocess, **not an OS
sandbox**. A reviewed OS/container/network isolation and an approved real scanner
remain **release dependencies for any real-data or hostile-PDF use**. Machine
readable summary: `deployment/parser-policy.json`.

## Enforced by `backend/workers/parser_runtime.py` and `parser_process.py`

| Boundary | Mechanism | Test |
|---|---|---|
| Size and rows | `STATEMENT_MAX_BYTES` (default 1 MiB, max 10 MiB), `STATEMENT_MAX_ROWS`; oversize refused before spawn | `tests/test_priv_ops_parser.py::test_rejected_runtime_cannot_stage_or_publish[bytes]`, `[rows]` |
| Wall time | `STATEMENT_TIMEOUT_SECONDS` shared by scanner and child; `parser_timeout` | same test `[timeout]` |
| Scanner failure | unavailable, late, malformed or rejecting verdict never authorises extraction | `tests/integration/test_ops2_controls.py::test_scanner_*`; `[scanner]`, `[malware]` |
| Separate process | `python -I` child, stdin/stdout pipes only, no temporary source file | `test_child_still_parses_exact_fixture` |
| Scrubbed environment | only `SYSTEMROOT/WINDIR/TEMP/TMP`; no keys, `PYTHONPATH`, shell | code review; policy file |
| Memory and CPU | Windows Job Object (256 MiB process memory, 5 s CPU, 1 active process); Linux `RLIMIT_AS/CPU/FSIZE/NOFILE`; failure to install limits fails closed | `test_real_child_denies_network_processes_and_enforces_limits` (real child: a 512 MiB allocation raises MemoryError) |
| Network and child processes | `socket` replaced plus an audit hook denying `socket.*`, `subprocess.*`, `os.exec/spawn/system/fork` | same real-child test |
| Archives | magic bytes for zip, gzip, bzip2, 7z refused without decompression | `[archive]` |
| Publication | any rejection leaves no staged rows, ledger entries or publication | `test_rejected_runtime_cannot_stage_or_publish` (six cases) |

Only the Windows Job Object path was exercised on this machine (Windows 11). The
Linux `resource` limits are written but were not run here.

## Not enforced (do not claim)

- Python-level socket/process denial can be bypassed by native code; there is no
  seccomp, namespace, container, firewall or filesystem confinement and no
  read-only root. Child output is bounded only by the fixed parser's schema.
- The scanner is a synthetic marker check, not malware detection. A future real
  scanner adapter must run in its own reviewed process; an in-process adapter
  that ignores its deadline can block a worker.
- No real bank fixture, PDF or OCR path is covered.

## Verification dependency

Container-level isolation (`network_mode: none` worker, non-root uid, read-only
filesystem, resource limits) cannot be claimed because no container ran on this
machine: the Docker engine was unavailable. To close it, someone with a running
engine must build `deployment/Dockerfile.local`, run the worker, show that
outbound connections and writes outside `/data` fail, and record the result.
