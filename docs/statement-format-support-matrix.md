# Statement import: format-support matrix

Status date 2026-11-15. No bank layout has been recognised, and no bank is claimed supported. Real-bank adapters
(T201, T205) stay pending until an authorised, redacted real sample exists. Every fixture below is fictional and lives
under `tests/fixtures/statements/`.

## Matrix

| Input | Status | Scope and evidence |
| --- | --- | --- |
| `synthetic-inr-v1` CSV/text (fictional canonical grammar) | Experimental, synthetic-only | Disabled in production-like config. Tests: `tests/test_stage_c_statements.py`, `tests/test_w4_import_generic.py`. |
| Generic CSV with manual column mapping (user picks date, description, reference, amount or debit/credit columns, delimiter, explicit date format) | Experimental, synthetic-only | Preview first, confirmed upload second, then the canonical parse, reconciliation and review. Tests: `tests/test_stage_l.py`, `tests/test_w4_import_generic.py`. |
| Any named bank's CSV | Unsupported (not recognised) | A user may map columns by hand; the app does not detect or vouch for any layout. |
| Any bank PDF | Unsupported | PDF magic bytes are refused or quarantined with a readable message. |
| Scanned PDF, photos, images, OCR | Explicitly unsupported | Rejected by content type and magic bytes. Nothing is sent to any outside service. |
| Password-protected files | Unsupported | No password is accepted or stored. |
| XLSX / XLS / OFX / QIF / JSON | Unsupported | Rejected as not CSV or text. |
| Credit-card statements | Unsupported | Only fictional debit accounts (`synthetic_debit`); cash accounts take manual evidence only. |

## Generic mapped CSV rules (what is checked)

- Size and row limits: `STATEMENT_MAX_BYTES` and `STATEMENT_MAX_ROWS`; limits are advertised at `GET /statement-formats`.
- Dates: the user states the format (`%Y-%m-%d`, `%d/%m/%Y`, `%d-%m-%Y`, `%m/%d/%Y`); it is never guessed. Two-digit
  years, impossible dates and future dates are rejected. If every date in the file reads validly as day/month either
  way, the preview sets `date_order_ambiguous: true`.
- Money: exact integer paise, at most two decimals, Indian or Western grouping. Exponent, `NaN`, currency symbols,
  brackets, `Dr`/`Cr` suffixes and three-decimal values are rejected, not rounded. Zero is rejected.
- Sign conventions: either one signed column, or separate debit and credit columns where exactly one is filled and a
  negative value in either is rejected (never flipped).
- References: a repeated reference in one file is an error. Identical rows without a reference are kept and warned
  (`possible_duplicate_of_line`).
- Text safety: formula-leading text is neutralised; NUL or control bytes quarantine the file.
- Balances: optional opening and closing balance, both or neither. When given, the preview shows an exact difference
  (`balance_check`: `verified`, `mismatch`, `unverified`) and the staged import reconciles again in the parser.
  Missing balances stay unknown, never zero; unknown needs explicit acknowledgement before publication; a mismatch
  blocks publication.
- Months: the preview lists the months covered (`months`); a row on the last or first day of a month stays in that month,
  including 29 February.
- Duplicates across imports: a stable reference matches an existing entry only when date and amount agree; otherwise
  rows with the same date, amount and text need an explicit match-or-distinct decision. Byte-identical re-upload returns
  the existing import.
- Isolation: another user's account or import returns 404.

## Pending on a real bank sample

Layout detection, header and footer variants, narration conventions, balance column placement, per-bank date and amount
quirks, multi-line narrations, and any compatibility claim. These must not be inferred or invented.
