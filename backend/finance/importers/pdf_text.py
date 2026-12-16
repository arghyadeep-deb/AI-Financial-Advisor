"""Text-based PDF bank statements -> plain rows (date, description, reference, debit, credit, balance).

Pilot preview only (``registry.pdf_active``). PDF bytes are opened only inside the sandboxed parser child
(``backend/workers/parser_process.py``), under the same byte, time, memory and no-network limits as the CSV
parser; ``as_csv``/``preview`` below only see the plain rows it returns. No OCR, no password: an encrypted
PDF that needs a password is refused and nothing is asked for or kept.

Two layers, so the line logic is testable without PDFs:
  * ``page_lines`` turns PDF bytes into lines of text with pypdf's layout mode (columns kept as spaces);
  * ``parse_lines`` finds the transaction table from its header row and reads each row by column position.

The rows are only a draft. They go through the same CSV preview, column check, balance check and review
before anything counts. Descriptions never execute or reach a model. No real bank layout or name is encoded:
the header words are the generic column names most Indian statements use.
"""
import io
import re
from datetime import date

from backend.finance.importers.synthetic import ParseError

MAX_PAGES = 50
MAX_DESCRIPTION = 200
MAX_REFERENCE = 80

MONTHS = {m: i for i, m in enumerate(
    ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'), 1)}
NUMERIC_DATE = r'\d{1,2}[/.-]\d{1,2}[/.-](?:\d{4}|\d{2})'
NAMED_DATE = r'\d{1,2}[ -](?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*[ ,-]+(?:\d{4}|\d{2})'
DATE = re.compile(r'(?:' + NUMERIC_DATE + '|' + NAMED_DATE + r')(?![\w/.-])', re.I)
DATE_ONLY = re.compile(r'^(?:' + NUMERIC_DATE + '|' + NAMED_DATE + r')$', re.I)
# Plain or Indian/Western grouped rupees with exactly two decimals; optional Dr/Cr marker.
AMOUNT = re.compile(r'^(-)?(?:rs\.?|inr|₹)?\s*((?:\d{1,3}(?:,\d{2,3})+|\d+)\.\d{2})\s*(?:\(?(dr|cr)\.?\)?)?$', re.I)
CHUNK = re.compile(r'\S+(?: \S+)*')          # text runs separated by two or more spaces

OPENING = re.compile(r'opening\s+bal|balance\s+b/?f|brought\s+forward|\bb/f\b', re.I)
CLOSING = re.compile(r'closing\s+bal|balance\s+c/?f|carried\s+forward|\bc/f\b', re.I)
# Lines that end a run of continuation text (page furniture, totals, summaries).
FURNITURE = re.compile(r'\bpage\s*\d|\bpage\b.*\bof\b|^\s*(?:grand\s+)?totals?\b|statement\s+(?:of|summary|period|from|for)|'
                       r'generated|\*\*\*|continued\s+on|end of statement|computer|disclaimer|^\s*-{3,}', re.I)


class _Column:
    __slots__ = ('role', 'start', 'end')

    def __init__(self, role, start, end):
        self.role, self.start, self.end = role, start, end


MARKER = re.compile(r'^\(?(dr|cr)\.?\)?$', re.I)          # a Dr/Cr marker in its own column


def _role(label):
    text = re.sub(r'\s+', ' ', label.strip().lower())
    if re.fullmatch(r'(?:dr|cr|debit|credit)\.?\s*/\s*(?:dr|cr|debit|credit)\.?|(?:txn |transaction )?type|d/c|c/d', text):
        return 'marker'
    if re.search(r'balance|\bbal\b', text):
        return 'balance'
    if re.search(r'value', text) and re.search(r'date|\bdt\b', text):
        return 'value_date'
    if re.fullmatch(r'(?:txn\.?|tran\.?|trans\.?|transaction|posting|post)?\s*(?:date|dt\.?)', text):
        return 'date'
    if re.search(r'withdraw|debit|\bdr\b|paid out|money out', text):
        return 'debit'
    if re.search(r'deposit|credit|\bcr\b|paid in|money in', text):
        return 'credit'
    if re.search(r'chq|cheque|\bref|utr|instrument', text):
        return 'reference'
    if re.search(r'narration|description|particular|details|remark', text):
        return 'description'
    if re.fullmatch(r'(?:txn |transaction )?amount(?: \(?(?:rs|inr|₹)\.?\)?)?', text):
        return 'amount'
    return None


def header_columns(line):
    """Columns of a transaction-table header line, or None when the line is not one."""
    columns = []
    for match in CHUNK.finditer(line):
        # A header chunk with no known role (a branch code, a serial number) still owns its column,
        # so text printed under it is not glued onto the description.
        columns.append(_Column(_role(match.group()) or 'other', match.start(), match.end()))
    roles = {c.role for c in columns}
    has_money = bool(roles & {'debit', 'credit', 'amount'})
    if 'date' not in roles or 'description' not in roles or not has_money:
        return None
    if 'balance' not in roles and not ({'debit', 'credit'} <= roles):
        return None
    return columns


TEXT_ROLES = frozenset({'description', 'reference', 'marker', 'other', 'date', 'value_date'})


def _nearest(columns, start, end, roles, *, align='centre'):
    """Role of the header column a chunk sits under: overlap first, then alignment.

    Text columns are left-aligned on most statements, so a long narration that runs under the next
    header still belongs to the column whose left edge it starts at."""
    best, best_key = None, None
    for column in columns:
        if column.role not in roles:
            continue
        gap = max(0, column.start - end, start - column.end)
        if align == 'left':
            offset = abs(column.start - start)
        else:
            offset = abs((column.start + column.end) - (start + end))
        key = (gap, offset)
        if best_key is None or key < best_key:
            best, best_key = column, key
    return best.role if best else None


def _paise(text):
    """(paise, marker) for an amount token, or None. Dr balance -> negative is the caller's call."""
    match = AMOUNT.match(text.strip())
    if not match:
        return None
    whole, _, cents = match.group(2).replace(',', '').partition('.')
    value = int(whole) * 100 + int(cents)
    return (-value if match.group(1) else value), (match.group(3) or '').lower() or None


def _date_parts(text):
    text = text.strip().lower()
    numeric = re.fullmatch(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})', text)
    if numeric:
        return 'numeric', int(numeric.group(1)), int(numeric.group(2)), numeric.group(3)
    named = re.fullmatch(r'(\d{1,2})[ -]([a-z]{3})[a-z]*[ ,-]+(\d{4}|\d{2})', text)
    if named and named.group(2) in MONTHS:
        return 'named', int(named.group(1)), MONTHS[named.group(2)], named.group(3)
    return None


def _to_date(parts, month_first):
    kind, first, second, year = parts
    day, month = (second, first) if kind == 'numeric' and month_first else (first, second)
    full_year = int(year) + 2000 if len(year) == 2 else int(year)
    try:
        return date(full_year, month, day)
    except ValueError:
        return None


def _leading_date(line):
    """(date text, end offset) when the line starts with a date (optionally after a serial number)."""
    stripped = line.lstrip()
    offset = len(line) - len(stripped)
    serial = re.match(r'\d{1,5}\s{2,}', stripped)
    if serial and not DATE.match(stripped):
        offset += serial.end()
        stripped = stripped[serial.end():]
    match = DATE.match(stripped)
    if not match:
        return None
    return match.group(), offset + match.end()


def _amount_lines(line):
    """All amount chunks of a line as (start, end, paise, marker)."""
    out = []
    for match in CHUNK.finditer(line):
        value = _paise(match.group())
        if value is not None:
            out.append((match.start(), match.end(), *value))
    return out


def _labelled_balance(line):
    """Opening or closing balance written on its own line: ('opening'|'closing', paise) or None."""
    amounts = _amount_lines(line)
    if not amounts:
        return None
    found = {}
    for kind, pattern in (('opening', OPENING), ('closing', CLOSING)):
        label = pattern.search(line)
        if label:
            after = [a for a in amounts if a[0] >= label.end()]
            if after:
                _, _, value, marker = after[0] if OPENING.search(line) and CLOSING.search(line) else after[-1]
                found[kind] = -abs(value) if marker == 'dr' else value
    return found or None


def _summary_balances(label_line, value_line):
    """A summary block: labels on one line ('Opening Balance ... Closing Bal'), figures on the next."""
    labels = [(m.start(), m.end(), m.group()) for m in CHUNK.finditer(label_line)]
    values = [(m.start(), m.end(), m.group()) for m in CHUNK.finditer(value_line)]
    if not values or any(_paise(v) is None and not re.fullmatch(r'\d+', v) for _, _, v in values):
        return {}
    out = {}
    for kind, pattern in (('opening', OPENING), ('closing', CLOSING)):
        label = next(((s, e) for s, e, t in labels if pattern.search(t)), None)
        if label is None:
            continue
        nearest = min(values, key=lambda v: (max(0, label[0] - v[1], v[0] - label[1]), abs(v[0] + v[1] - sum(label))))
        parsed = _paise(nearest[2])
        if parsed is not None:
            out[kind] = -abs(parsed[0]) if parsed[1] == 'dr' else parsed[0]
    return out


def _clean(text):
    """One line of plain text: control characters and runs of whitespace become single spaces."""
    return ' '.join(''.join(ch if ch >= ' ' else ' ' for ch in text).split())


def parse_lines(pages, *, max_rows):
    """Read transaction rows from text lines (a list of pages, each a list of lines)."""
    columns = None
    rows, current = [], None
    opening = closing = None
    skipped = 0
    pending_labels = None

    def close_current():
        nonlocal current
        current = None

    for lines in pages:
        close_current()
        for raw in lines:
            line = raw.replace('\t', '    ').rstrip()
            if not line.strip():
                continue
            if pending_labels is not None:
                found = _summary_balances(pending_labels, line)
                pending_labels = None
                if found:
                    opening = found.get('opening', opening)
                    closing = found.get('closing', closing)
                    close_current()
                    continue
            found_header = header_columns(line)
            if found_header:
                columns = found_header
                close_current()
                continue
            leading = _leading_date(line)
            labelled = _labelled_balance(line)
            if labelled:
                if 'opening' in labelled and opening is None:
                    opening = labelled['opening']
                if 'closing' in labelled:
                    closing = labelled['closing']
                close_current()
                continue
            if OPENING.search(line) and CLOSING.search(line) and not _amount_lines(line):
                pending_labels = line
                close_current()
                continue
            if columns is None:
                continue
            if leading is None:
                if current is None or _amount_lines(line) or FURNITURE.search(line):
                    if _amount_lines(line) and not FURNITURE.search(line):
                        skipped += 1            # figures we could not place; page furniture is not counted
                    close_current()
                    continue
                for match in CHUNK.finditer(line):
                    role = _nearest(columns, match.start(), match.end(), TEXT_ROLES, align='left')
                    if role in ('description', 'reference'):
                        current[role] = (current[role] + ' ' + match.group()).strip()
                continue
            date_text, after = leading
            dates = [(after - len(date_text), after, date_text)]
            amounts, texts = [], []
            for match in CHUNK.finditer(line, after):
                chunk = match.group()
                value = _paise(chunk)
                if value is not None:
                    amounts.append((match.start(), match.end(), *value))
                elif DATE_ONLY.match(chunk):
                    dates.append((match.start(), match.end(), chunk))
                else:
                    texts.append((match.start(), match.end(), chunk))
            if not amounts:
                skipped += 1
                close_current()
                continue
            if len(dates) > 1 and any(c.role == 'date' for c in columns):
                # Transaction date and value date both printed: keep the one under the transaction-date header.
                under_date = [d for d in dates if _nearest(columns, d[0], d[1], {'date', 'value_date'}) == 'date']
                if under_date:
                    date_text = under_date[0][2]
            row = {'date_text': date_text, 'description': '', 'reference': '',
                   'debit': None, 'credit': None, 'balance': None, 'amount': None, 'marker': None}
            column_marker = None
            for start, end, chunk in texts:
                role = _nearest(columns, start, end, TEXT_ROLES, align='left')
                if role == 'marker' and MARKER.match(chunk):
                    column_marker = MARKER.match(chunk).group(1).lower()
                elif role in ('description', 'reference'):
                    row[role] = (row[role] + ' ' + chunk).strip()
            numeric = {'debit', 'credit', 'amount', 'balance'}
            balance_column = any(c.role == 'balance' for c in columns)
            if balance_column and len(amounts) >= 2:
                start, end, value, marker = amounts.pop()
                row['balance'] = -abs(value) if marker == 'dr' else value
            elif balance_column and len(amounts) == 1 and _nearest(columns, *amounts[0][:2], numeric) == 'balance':
                start, end, value, marker = amounts.pop()
                row['balance'] = -abs(value) if marker == 'dr' else value
            for start, end, value, marker in amounts:
                if value == 0:
                    continue
                role = _nearest(columns, start, end, numeric - {'balance'}) or 'amount'
                marker = marker or column_marker
                if marker == 'dr':
                    role = 'debit'
                elif marker == 'cr':
                    role = 'credit'
                if row[role] is not None:
                    role = 'amount'
                row[role] = value
                row['marker'] = marker or column_marker or row['marker']
            if OPENING.search(row['description']) and row['debit'] is None and row['credit'] is None:
                if opening is None and row['balance'] is not None:
                    opening = row['balance']
                close_current()
                continue
            if CLOSING.search(row['description']) and row['debit'] is None and row['credit'] is None:
                if row['balance'] is not None:
                    closing = row['balance']
                close_current()
                continue
            if row['debit'] is None and row['credit'] is None and row['amount'] is None:
                skipped += 1
                close_current()
                continue
            if len(rows) >= max_rows:
                raise ParseError('row_limit')
            rows.append(row)
            current = row
    return rows, opening, closing, columns, skipped


def _resolve_directions(rows, opening):
    """Debit/credit from position or Dr/Cr marker; the running balance settles a row it can prove."""
    checked = matched = 0
    previous = opening
    for row in rows:
        amount = row['debit'] if row['debit'] is not None else row['credit'] if row['credit'] is not None else row['amount']
        if previous is not None and row['balance'] is not None and amount is not None:
            checked += 1
            if abs(row['balance'] - previous) == abs(amount):
                matched += 1
        previous = row['balance'] if row['balance'] is not None else None
    trust_balance = checked > 0 and matched * 10 >= checked * 9
    previous = opening
    for row in rows:
        single = [k for k in ('debit', 'credit', 'amount') if row[k] is not None]
        if len(single) == 1:
            key = single[0]
            value = abs(row[key])
            direction = {'debit': 'debit', 'credit': 'credit'}.get(key)
            if row['marker'] in ('dr', 'cr'):
                direction = 'debit' if row['marker'] == 'dr' else 'credit'
            elif trust_balance and previous is not None and row['balance'] is not None \
                    and abs(row['balance'] - previous) == value and value:
                direction = 'credit' if row['balance'] > previous else 'debit'
            if direction is None and row[key] < 0:
                direction = 'debit'
            row['debit'] = row['credit'] = row['amount'] = None
            if direction is None:
                row['amount'] = value          # unknown direction: left for the person to fix in preview
            else:
                row[direction] = value
        previous = row['balance']
    return trust_balance


def _date_order(rows):
    numeric = [p for p in (_date_parts(r['date_text']) for r in rows) if p and p[0] == 'numeric']
    if any(p[1] > 12 for p in numeric):
        return 'day_first'
    if any(p[2] > 12 for p in numeric):
        return 'month_first'
    return 'day_first_assumed' if numeric else 'day_first'


def finish(rows, opening, closing):
    """Final plain rows plus balances. Opening/closing come from the statement, else from its running balance."""
    order = _date_order(rows)
    out = []
    for row in rows:
        parts = _date_parts(row['date_text'])
        posted = _to_date(parts, order == 'month_first') if parts else None
        reference = _clean(row['reference'])[:MAX_REFERENCE]
        if reference and not re.search(r'[1-9A-Za-z]', reference):
            reference = ''                    # all-zero placeholders are not references
        out.append({'date': posted.isoformat() if posted else _clean(row['date_text']),
                    'description': _clean(row['description'])[:MAX_DESCRIPTION],
                    'reference': reference, 'debit': row['debit'], 'credit': row['credit'],
                    'amount': row['amount'], 'balance': row['balance']})
    source = 'statement' if opening is not None and closing is not None else None
    if source is None and out and all(r['balance'] is not None for r in out) \
            and all(r['amount'] is None for r in out):
        signed = [(r['credit'] or 0) - (r['debit'] or 0) for r in out]
        start = out[0]['balance'] - signed[0]
        running, chained = start, True
        for value, r in zip(signed, out):
            running += value
            chained = chained and running == r['balance']
        if chained:
            opening = start if opening is None else opening
            closing = out[-1]['balance'] if closing is None else closing
            source = 'running_balance'
    if source is None:
        opening = closing = None
    return out, opening, closing, source, order


def page_lines(content, *, max_pages):
    """Lines of each page's text. Raises ParseError with a plain code for every refusal."""
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError, FileNotDecryptedError
    except ImportError as exc:                  # pragma: no cover - dependency missing
        raise ParseError('parser_failure') from exc
    try:
        reader = PdfReader(io.BytesIO(content), strict=False)
        if reader.is_encrypted:
            # Only the empty password is tried (an "owner password" lock that any viewer opens).
            # A statement that needs a real password is refused; no password is ever asked for or kept.
            try:
                if not reader.decrypt(''):
                    raise ParseError('pdf_password_protected')
            except (FileNotDecryptedError, NotImplementedError, ValueError) as exc:
                raise ParseError('pdf_password_protected') from exc
        count = len(reader.pages)
        if count == 0:
            raise ParseError('pdf_no_text')
        if count > max_pages:
            raise ParseError('pdf_too_many_pages')
        pages = []
        for page in reader.pages:
            text = page.extract_text(extraction_mode='layout') or ''
            pages.append(text.splitlines())
    except ParseError:
        raise
    except FileNotDecryptedError as exc:
        raise ParseError('pdf_password_protected') from exc
    except (PdfReadError, ValueError, KeyError, TypeError, AttributeError, IndexError,
            RecursionError, ZeroDivisionError, OverflowError, AssertionError) as exc:
        raise ParseError('pdf_unreadable') from exc
    if not any(re.search(r'[A-Za-z0-9]', line) for lines in pages for line in lines):
        raise ParseError('pdf_no_text')
    return pages


def parse_pdf(content, *, max_rows, max_bytes, max_pages=MAX_PAGES):
    """Plain rows from a text PDF. Every refusal is a ParseError whose code the API turns into plain English."""
    if len(content) > max_bytes:
        raise ParseError('file_too_large')
    if not content.startswith(b'%PDF-'):
        raise ParseError('pdf_unreadable')
    pages = page_lines(content, max_pages=max_pages)
    rows, opening, closing, columns, skipped = parse_lines(pages, max_rows=max_rows)
    if columns is None or not rows:
        raise ParseError('pdf_no_table')
    _resolve_directions(rows, opening)
    out, opening, closing, source, order = finish(rows, opening, closing)
    return {'rows': out, 'opening_paise': opening, 'closing_paise': closing, 'balance_source': source,
            'date_order': order, 'pages': len(pages), 'skipped_lines': skipped}


# ---- into the CSV path ------------------------------------------------------------------------------------
# The PDF rows are written out as a plain CSV with fixed columns and checked by ``mapped.preview``, the very
# same validation a bank CSV gets (dates, amounts, duplicate references, duplicate rows, formula-like text,
# balance check). The confirmed result then becomes the canonical text the background job reads.
CSV_MAPPING = {'delimiter': ',', 'has_header': True, 'date_column': 0, 'date_format': '%Y-%m-%d',
               'description_column': 1, 'reference_column': 2, 'amount_mode': 'signed', 'amount_column': 3}


def _rupees(paise):
    return f"{'-' if paise < 0 else ''}{abs(paise) // 100}.{abs(paise) % 100:02d}"


def as_csv(parsed):
    """The parsed PDF rows as CSV bytes (date, description, reference, signed rupees). Unknown direction: empty."""
    import csv
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['date', 'description', 'reference', 'amount'])
    for row in parsed['rows']:
        if row['credit'] is not None:
            amount = _rupees(row['credit'])
        elif row['debit'] is not None:
            amount = _rupees(-row['debit'])
        else:
            amount = ''
        writer.writerow([row['date'], row['description'], row['reference'], amount])
    return out.getvalue().encode('utf-8')


def preview(parsed, *, max_rows):
    """``mapped.preview`` over the PDF rows, with problems numbered by statement row (1 = first transaction)."""
    from backend.finance.importers import mapped
    content = as_csv(parsed)
    result = mapped.preview(content, mapped.Mapping(**CSV_MAPPING), max_rows=max_rows, max_bytes=len(content) + 1,
                            opening_paise=parsed['opening_paise'], closing_paise=parsed['closing_paise'])
    unknown = {number for number, row in enumerate(parsed['rows'], 1)
               if row['debit'] is None and row['credit'] is None}
    for problem in result['errors'] + result['warnings']:
        problem.pop('message', None)            # CSV wording names CSV columns; the PDF view words its own problems
        problem.pop('column', None)
        if problem['line']:
            problem['line'] -= 1                # CSV line 2 is statement row 1
        if 'other_line' in problem:
            problem['other_line'] -= 1
        if problem['code'] == 'invalid_amount' and problem['line'] in unknown:
            problem['code'] = 'unknown_direction'
    for row in result['all_rows']:
        row['line'] -= 1
    # Dates in a PDF are read day-first (the Indian convention) unless the statement itself proves otherwise.
    # When no date can prove it, say so, exactly as the CSV preview does for an explicit format.
    result['date_order_ambiguous'] = parsed['date_order'] == 'day_first_assumed' and bool(result['all_rows']) and all(
        (d := date.fromisoformat(r['posting_date'])).day <= 12 and d.day != d.month for r in result['all_rows'])
    result['date_order'] = 'month_first' if parsed['date_order'] == 'month_first' else 'day_first'
    result['source'] = 'pdf'
    result['pages'] = parsed['pages']
    result['balance_source'] = parsed['balance_source']
    result['skipped_lines'] = parsed['skipped_lines']
    return result
