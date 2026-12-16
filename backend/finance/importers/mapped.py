"""User-mapped CSV import. The user says which column is which; nothing is guessed.

Pure functions, no I/O. Output is converted to the canonical synthetic text so the existing sandboxed parser,
reconciliation and review path stay the single route into the ledger. No real bank layout is encoded here.
"""
import csv
import io
import re
from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from backend.core.money import rupees_to_paise, check_paise, MoneyError
from backend.core.india_date import india_today

AMOUNT = re.compile(r'^-?(\d+|\d{1,3}(,\d{2,3})+)(\.\d{1,2})?$')   # plain or Indian/Western grouping, max 2 decimals
FORMULA_LEAD = ('=', '+', '-', '@', '\t', '\r')
MAGIC = (b'%PDF', b'\x89PNG', b'\xff\xd8\xff', b'GIF8', b'II*\x00', b'MM\x00*', b'BM', b'RIFF')


class MappingError(ValueError):
    pass


class Mapping(BaseModel):
    model_config = ConfigDict(extra='forbid')
    delimiter: Literal[',', ';', '\t'] = ','
    has_header: bool = True
    date_column: StrictInt = Field(ge=0, le=50)
    date_format: Literal['%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%m/%d/%Y']   # explicit; never guessed
    description_column: StrictInt = Field(ge=0, le=50)
    reference_column: StrictInt | None = Field(default=None, ge=0, le=50)
    amount_mode: Literal['signed', 'debit_credit']
    amount_column: StrictInt | None = Field(default=None, ge=0, le=50)
    debit_column: StrictInt | None = Field(default=None, ge=0, le=50)
    credit_column: StrictInt | None = Field(default=None, ge=0, le=50)

    @model_validator(mode='after')
    def consistent(self):
        if self.amount_mode == 'signed' and (self.amount_column is None or self.debit_column is not None
                                             or self.credit_column is not None):
            raise ValueError('signed mode needs exactly an amount column')
        if self.amount_mode == 'debit_credit' and (self.amount_column is not None or self.debit_column is None
                                                    or self.credit_column is None or self.debit_column == self.credit_column):
            raise ValueError('debit_credit mode needs distinct debit and credit columns')
        return self


def reject_binary(content):
    if any(content.startswith(m) for m in MAGIC):
        raise MappingError('unsupported_scanned_or_image')
    if b'EICAR' in content or any(b < 32 and b not in (9, 10, 13) for b in content):
        raise MappingError('quarantined_scan')


def safe_text(value):
    value = ''.join(ch for ch in value.strip() if ch >= ' ' or ch == '\t').replace('\t', ' ')
    return ("'" + value) if value.startswith(FORMULA_LEAD) else value


def _cell(fields, index):
    return fields[index].strip() if index is not None and index < len(fields) else None


def _money(text, *, negate=False, allow_negative=True):
    if not text or not AMOUNT.match(text):
        raise MappingError('invalid_amount')
    if not allow_negative and text.startswith('-'):   # signed value in a debit/credit column is ambiguous: reject, never flip
        raise MappingError('invalid_amount')
    try:
        value = check_paise(rupees_to_paise(text, allow_negative=True))
    except MoneyError as exc:
        raise MappingError('invalid_amount') from exc
    return -value if negate else value


ZERO = re.compile(r'^-?0+(\.0{1,2})?$')


def _empty(text):
    """Blank, or a plain zero such as 0 or 0.00, counts as empty in the unused debit/credit column."""
    return not text or bool(ZERO.match(text))


def balance_paise(text):
    """Exact optional statement balance from the user; raises MappingError('invalid_balance')."""
    try:
        return _money(str(text).strip())
    except MappingError as exc:
        raise MappingError('invalid_balance') from exc


def _name(headers, mapping, attr, fallback):
    index = getattr(mapping, attr)
    if index is not None and index < len(headers) and headers[index].strip():
        return headers[index].strip()[:40]
    return fallback


def _problem(line, code, detail, headers, mapping):
    """An error entry that says the row, the column and what to change (code stays stable)."""
    out = {'line': line, 'code': code}
    if code == 'invalid_amount' and detail:
        col = detail['column']
        label = {'amount': _name(headers, mapping, 'amount_column', 'amount'), 'debit': _name(headers, mapping, 'debit_column', 'debit'),
                 'credit': _name(headers, mapping, 'credit_column', 'credit')}.get(col, 'debit/credit')
        out['column'] = label
        out['message'] = f"Row {line}, column '{label}': {detail['hint']}"
    elif code == 'invalid_date':
        label = _name(headers, mapping, 'date_column', 'date')
        out['column'] = label
        out['message'] = f"Row {line}, column '{label}': the date does not match the format you chose. Change the date format or correct the date."
    elif code == 'invalid_description':
        label = _name(headers, mapping, 'description_column', 'description')
        out['column'] = label
        out['message'] = f"Row {line}, column '{label}': the description is empty or longer than 200 characters. Fill it in or shorten it."
    elif code == 'future_date':
        label = _name(headers, mapping, 'date_column', 'date')
        out['column'] = label
        out['message'] = f"Row {line}, column '{label}': the date is in the future. Correct the date."
    elif code == 'duplicate_reference':
        label = _name(headers, mapping, 'reference_column', 'reference')
        out['column'] = label
        out['message'] = f"Row {line}, column '{label}': this reference already appears on an earlier row. Make it unique or leave it empty."
    return out


def preview(content, mapping, *, max_rows, max_bytes, sample=20, opening_paise=None, closing_paise=None):
    """Validate every row; return a bounded sample plus all problems. `ok` only when nothing is wrong."""
    if len(content) > max_bytes:
        raise MappingError('file_too_large')
    reject_binary(content)
    try:
        text = content.decode('utf-8-sig')
    except UnicodeError as exc:
        raise MappingError('not_utf8') from exc
    try:
        records = list(csv.reader(io.StringIO(text), delimiter=mapping.delimiter, strict=True))
    except csv.Error as exc:
        raise MappingError('invalid_csv') from exc
    headers = records[0] if records and mapping.has_header else []
    start = 2 if mapping.has_header else 1
    body = records[1:] if mapping.has_header else records
    body = [(n, r) for n, r in enumerate(body, start) if any(c.strip() for c in r)]
    if len(body) > max_rows:
        raise MappingError('row_limit')
    rows, errors, warnings, references, seen = [], [], [], set(), {}
    needed = [i for i in (mapping.date_column, mapping.description_column, mapping.reference_column,
                          mapping.amount_column, mapping.debit_column, mapping.credit_column) if i is not None]
    for line, fields in body:
        if len(fields) <= max(needed):
            errors.append({'line': line, 'code': 'missing_columns', 'message': f'Row {line} has {len(fields)} columns but the mapping needs at least {max(needed)+1}. '
                           'Check the separator, or fix or remove this row.'})
            continue
        problems = []
        try:
            posted = datetime.strptime(fields[mapping.date_column].strip(), mapping.date_format).date()
            if posted > india_today():
                problems.append('future_date')
        except ValueError:
            posted = None
            problems.append('invalid_date')
        raw_description = fields[mapping.description_column].strip()
        description = safe_text(raw_description)
        if not 1 <= len(description) <= 200:
            problems.append('invalid_description')
        amount = None
        detail = None
        try:
            if mapping.amount_mode == 'signed':
                amount = _money(_cell(fields, mapping.amount_column))
            else:
                debit, credit = _cell(fields, mapping.debit_column), _cell(fields, mapping.credit_column)
                debit_empty, credit_empty = _empty(debit), _empty(credit)
                if debit_empty and credit_empty:
                    detail = {'column': 'debit/credit', 'hint': 'Both the debit and credit cells are empty or zero. Enter the amount in one of them.'}
                    raise MappingError('invalid_amount')
                if not debit_empty and not credit_empty:
                    detail = {'column': 'debit/credit', 'hint': 'Both the debit and credit cells have an amount. Keep the amount in one and clear (or set to 0) the other.'}
                    raise MappingError('invalid_amount')
                amount = (_money(debit, negate=True, allow_negative=False) if credit_empty
                          else _money(credit, allow_negative=False))
            if amount == 0:
                raise MappingError('invalid_amount')
        except MappingError:
            problems.append('invalid_amount')
            if detail is None:
                column = 'amount' if mapping.amount_mode == 'signed' else ('debit' if not _empty(_cell(fields, mapping.debit_column)) else 'credit')
                detail = {'column': column, 'hint': f'The {column} value is not a valid amount. Use digits with at most 2 decimals and no currency symbol '
                          '(for example 1,250.50), and no minus sign in a debit or credit column.' if mapping.amount_mode != 'signed'
                          else 'The amount is empty, zero or not a valid number. Use digits with at most 2 decimals, negative for money out, and not zero.'}
        reference = (_cell(fields, mapping.reference_column) or '')[:80] or None
        if reference and reference in references:
            problems.append('duplicate_reference')
        if reference:
            references.add(reference)
        if problems:
            errors.extend(_problem(line, p, detail, headers, mapping) for p in problems)
            continue
        key = (posted, amount, description)
        if key in seen:
            warnings.append({'line': line, 'code': 'possible_duplicate_of_line', 'other_line': seen[key]})
        seen.setdefault(key, line)
        if raw_description.startswith(FORMULA_LEAD):
            warnings.append({'line': line, 'code': 'formula_like_text_neutralised'})
        rows.append({'line': line, 'posting_date': posted.isoformat(), 'description': description,
                     'reference': reference, 'amount_paise': amount})
    if not rows and not errors:
        errors.append({'line': 0, 'code': 'empty_statement'})
    # An explicit format is never guessed, but a file where every date reads validly both ways is flagged.
    # Reported as a separate flag, not in `warnings`, so the warning contract stays unchanged.
    ambiguous_order = bool(rows) and mapping.date_format != '%Y-%m-%d' and all(
        (d := date.fromisoformat(r['posting_date'])).day <= 12 and d.day != d.month for r in rows)
    if (opening_paise is None) != (closing_paise is None):
        raise MappingError('missing_balance')
    total = sum(r['amount_paise'] for r in rows)
    difference = None if opening_paise is None else check_paise(opening_paise + total - closing_paise)
    if difference:
        warnings.append({'line': 0, 'code': 'balance_mismatch'})
    return {'headers': [h[:80] for h in headers], 'row_count': len(rows), 'rows': rows[:sample], 'all_rows': rows,
            'errors': errors[:200], 'error_count': len(errors), 'warnings': warnings[:200],
            'opening_paise': opening_paise, 'closing_paise': closing_paise, 'difference_paise': difference,
            'balance_check': 'unverified' if difference is None else 'verified' if difference == 0 else 'mismatch',
            'date_order_ambiguous': ambiguous_order,
            'months': sorted({r['posting_date'][:7] for r in rows}),
            'start_date': min((r['posting_date'] for r in rows), default=None),
            'end_date': max((r['posting_date'] for r in rows), default=None),
            'ok': not errors and bool(rows)}


def to_canonical(account_token, result):
    """Canonical synthetic text: unknown category and no balances, so review and balance checks stay explicit."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    def rupees(value):
        return '' if value is None else f"{'-' if value < 0 else ''}{abs(value) // 100}.{abs(value) % 100:02d}"
    writer.writerow(['SYNTHETIC-INR-v1', account_token, result['start_date'], result['end_date'],
                     rupees(result.get('opening_paise')), rupees(result.get('closing_paise'))])
    writer.writerow(['date', 'description', 'reference', 'signed_rupees', 'category'])
    for r in result['all_rows']:
        sign = '-' if r['amount_paise'] < 0 else ''
        paise = abs(r['amount_paise'])
        writer.writerow([r['posting_date'], r['description'], r['reference'] or '',
                         f'{sign}{paise // 100}.{paise % 100:02d}', 'unknown'])
    return out.getvalue().encode('utf-8')
