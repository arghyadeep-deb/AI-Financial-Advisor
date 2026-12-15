# Synthetic statement v1

Fictional INR debit accounts only, no real bank layout or customer data. Not a
released bank or card adapter. CSV and text use the identical UTF-8 CSV grammar.

First line: `SYNTHETIC-INR-v1,account_token,YYYY-MM-DD,YYYY-MM-DD,opening_rupees,closing_rupees`.
Both balances may be empty (unverified); exactly one missing balance is invalid.
Next line must be `date,description,reference,signed_rupees,category`.
Subsequent lines are posted activity: ISO date, description (1..200), optional
account-scoped stable reference (max 80), signed exact rupees, category. Positive
means credit. Never supply an actual bank identifier. Categories are synthetic
user assertions, not inferred salary or bank-confirmed facts; `unknown` is valid.
API `/statement-formats` enumerates categories and runtime limits. Splits use
signed integer paise. Dates outside declared coverage or in the future fail closed.

`supported.csv`: FIN-01 income 4,500,000 paise, spending 5,500,000, shortfall
1,000,000; opening 2,000,000 -> closing 1,000,000. Exact duplicates use these
same bytes in tests (no duplicate fixture copy). `overlap.csv` corroborates both
January entries and adds a February fee. `distinct.csv` proves identical genuine
debits without references remain two entries. `mismatch.csv` has a 100-paise
difference and cannot publish. `unsupported.txt` cannot reach staging.

PDF, scanned/protected inputs, OCR, real bank formats and external scanners are
unsupported/disabled. Text allowlist scanning is solely a synthetic development
control; OS sandboxing and a production scanner remain release requirements.

## W4 generic and boundary fixtures (all fictional)

Canonical grammar, parsed by `synthetic.parse`: `month_boundary.csv` (31 Jan / 1 Feb), `leap_day.csv` (29 Feb 2024),
`overlap_earlier_period.csv` and `overlap_later_period.csv` (shared reference `P-1`), `unverified_balances.csv`
(both balances empty), and rejection cases `out_of_period.csv`, `ambiguous_date.csv`, `three_decimals.csv`,
`one_balance_missing.csv`, `direction_conflict.csv`, `duplicate_reference.csv`, `zero_amount.csv`.

Generic mapped CSV (`generic/`, mapping chosen in the tests, not tied to any bank): `signed_dmy.csv`,
`debit_credit_semicolon.csv`, `negative_in_debit_column.csv`, `ambiguous_all_dmy.csv`, `impossible_date.csv`,
`two_digit_year.csv`, `three_decimals.csv`, `parentheses_negative.csv`, `dr_cr_suffix.csv`,
`repeated_rows_no_reference.csv`, `duplicate_reference.csv`, `spans_two_months.csv`, `formula_text.csv`,
`nul_byte.csv`, `scanned_placeholder.pdf` (text stub, not a real PDF). Tests: `tests/test_w4_import_generic.py`.
Format status: `docs/statement-format-support-matrix.md`.
