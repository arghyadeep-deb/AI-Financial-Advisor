"""Text-PDF bank statements (pilot preview): reading, refusals and the end-to-end route into review.

All PDFs are generated here with reportlab from made-up rows (tests/finance/pdf_statement_fixtures.py).
No real bank file, person or account is used.
"""
import base64
import json
from datetime import date, timedelta

import pytest
from cryptography.fernet import Fernet
from reportlab.lib import pdfencrypt

from backend.core.config import config
from backend.finance.importers import pdf_text
from backend.finance.importers.registry import pdf_message
from backend.finance.importers.synthetic import ParseError
from backend.workers.parser_runtime import extract_pdf
from tests.finance import pdf_statement_fixtures as fx
from tests.test_stage_c_platform import auth

OPENING = 5000000                                  # 50,000.00
SPECS = [
    (0, 'UPI/123456789012/Grocery Mart/Sample', 'UPI001', 125050, None),
    (1, 'NEFT-SALARY EXAMPLE EMPLOYER PVT LTD', 'NEFT991', None, 8500000),
    (2, 'ATM WDL SAMPLE NAGAR', '', 500000, None),
    (4, 'INTEREST CREDIT', '', None, 1234),
    (14, 'EMI LOAN 0001 SAMPLE FINANCE', 'ACH777', 1234567, None),
]
WRAP = {1: 'MONTHLY PAY APR'}                      # row 2's narration runs onto a second line
EXPECTED = [
    ('2026-04-01', 'UPI/123456789012/Grocery Mart/Sample', 'UPI001', 125050, None, 4874950),
    ('2026-04-02', 'NEFT-SALARY EXAMPLE EMPLOYER PVT LTD MONTHLY PAY APR', 'NEFT991', None, 8500000, 13374950),
    ('2026-04-03', 'ATM WDL SAMPLE NAGAR', '', 500000, None, 12874950),
    ('2026-04-05', 'INTEREST CREDIT', '', None, 1234, 12876184),
    ('2026-04-15', 'EMI LOAN 0001 SAMPLE FINANCE', 'ACH777', 1234567, None, 11641617),
]
CLOSING = 11641617                                 # 1,16,416.17
NET = CLOSING - OPENING
LAYOUTS = ['sbi', 'hdfc', 'icici', 'axis', 'kotak', 'amount_drcr']


def rows():
    out = fx.sample_rows(OPENING, SPECS)
    out[0]['value_date'] = out[0]['date'] + timedelta(days=1)   # value date differs: the transaction date wins
    return out


def statement(layout, **kw):
    return fx.build(layout, rows(), opening=OPENING, closing=CLOSING, wrap=WRAP, **kw)


def parse(content, **kw):
    return pdf_text.parse_pdf(content, max_rows=kw.pop('max_rows', 1000), max_bytes=kw.pop('max_bytes', 10 ** 7), **kw)


def plain(parsed):
    return [(r['date'], r['description'], r['reference'], r['debit'], r['credit'], r['balance']) for r in parsed['rows']]


# ---- layouts --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('layout', LAYOUTS)
def test_each_layout_reads_exact_rows_and_balances(layout):
    parsed = parse(statement(layout))
    # The one-amount-column layout has no reference column.
    expected = [e[:2] + ('',) + e[3:] for e in EXPECTED] if layout == 'amount_drcr' else EXPECTED
    assert plain(parsed) == expected
    assert (parsed['opening_paise'], parsed['closing_paise'], parsed['balance_source']) == (OPENING, CLOSING, 'statement')
    assert parsed['pages'] == 1
    preview = pdf_text.preview(parsed, max_rows=1000)
    assert preview['ok'] and preview['row_count'] == 5 and preview['error_count'] == 0
    assert [r['amount_paise'] for r in preview['all_rows']] == [-125050, 8500000, -500000, 1234, -1234567]
    assert sum(r['amount_paise'] for r in preview['all_rows']) == NET == 6641617
    assert (preview['balance_check'], preview['difference_paise']) == ('verified', 0)
    assert (preview['start_date'], preview['end_date'], preview['source']) == ('2026-04-01', '2026-04-15', 'pdf')
    assert preview['date_order_ambiguous'] is False          # the 15th proves day-first


def test_layout_date_styles_are_the_ones_asked_for():
    styles = {name: fx.LAYOUTS[name]['date_style'] for name in LAYOUTS}
    assert set(styles.values()) == {'dd mon yyyy', 'dd/mm/yy', 'dd/mm/yyyy', 'dd-mm-yyyy', 'dd-mon-yy'}


def test_multi_page_statement_with_repeated_headers_and_page_numbers():
    specs = [(day % 28, f'UPI/{700000 + day}/SAMPLE SHOP {day}', f'R{day:04d}', 10000 + day if day % 4 else None,
              None if day % 4 else 250000 + day) for day in range(60)]
    made = fx.sample_rows(OPENING, specs)
    closing = made[-1]['balance']
    parsed = parse(fx.build('hdfc', made, opening=OPENING, closing=closing, rows_per_page=25,
                            wrap={24: 'LAST ROW OF PAGE ONE CONTINUES'}))
    assert parsed['pages'] == 3 and len(parsed['rows']) == 60
    assert parsed['rows'][24]['description'] == 'UPI/700024/SAMPLE SHOP 24 LAST ROW OF PAGE ONE CONTINUES'
    assert parsed['rows'][25]['description'] == 'UPI/700025/SAMPLE SHOP 25'      # page break closes the row
    assert [r['balance'] for r in parsed['rows']] == [r['balance'] for r in made]
    assert parsed['skipped_lines'] == 0
    preview = pdf_text.preview(parsed, max_rows=1000)
    credits = sum(r['credit'] or 0 for r in made)
    debits = sum(r['debit'] or 0 for r in made)
    assert preview['ok'] and preview['balance_check'] == 'verified'
    assert sum(r['amount_paise'] for r in preview['all_rows']) == credits - debits == closing - OPENING


def test_wrapped_descriptions_on_several_rows_and_before_the_footer():
    wrap = {0: 'PAYMENT FOR GROCERIES', 2: 'CARD XX0000', 4: 'INSTALMENT 3 OF 12'}
    parsed = parse(fx.build('sbi', rows(), opening=OPENING, closing=CLOSING, wrap=wrap))
    assert [r['description'] for r in parsed['rows']] == [
        'UPI/123456789012/Grocery Mart/Sample PAYMENT FOR GROCERIES', 'NEFT-SALARY EXAMPLE EMPLOYER PVT LTD',
        'ATM WDL SAMPLE NAGAR CARD XX0000', 'INTEREST CREDIT', 'EMI LOAN 0001 SAMPLE FINANCE INSTALMENT 3 OF 12']
    assert [r['debit'] for r in parsed['rows']] == [125050, None, 500000, None, 1234567]


def test_statement_without_opening_line_falls_back_to_running_balance():
    parsed = parse(fx.build('axis', rows(), wrap=WRAP))
    assert parsed['balance_source'] == 'running_balance'
    assert (parsed['opening_paise'], parsed['closing_paise']) == (OPENING, CLOSING)


def test_owner_password_only_pdf_opens_like_any_viewer_would():
    locked = pdfencrypt.StandardEncryption('', ownerPassword='made-up-owner-secret', strength=128)
    assert plain(parse(statement('hdfc', encrypt=locked))) == EXPECTED


# ---- the line reader (no PDF needed) ----------------------------------------------------------------------------
HEAD = 'Date          Narration                         Debit          Credit          Balance'


def lines(*body):
    rows, opening, closing, columns, skipped = pdf_text.parse_lines([[HEAD, *body]], max_rows=100)
    pdf_text._resolve_directions(rows, opening)
    return pdf_text.finish(rows, opening, closing)


@pytest.mark.parametrize('text,iso', [('01/04/2026', '2026-04-01'), ('01-04-2026', '2026-04-01'),
                                      ('01 Apr 2026', '2026-04-01'), ('01-Apr-26', '2026-04-01'),
                                      ('13.04.2026', '2026-04-13'), ('02 Sept 2026', '2026-09-02')])
def test_date_formats(text, iso):
    out, *_ = lines(f'{text:<14}Sample shop                         1,23,456.78                     2,00,000.00')
    assert out[0]['date'] == iso and out[0]['debit'] == 12345678 and out[0]['balance'] == 20000000


def test_indian_and_western_grouping_dr_balance_and_zero_placeholders():
    out, *_ = lines('01/04/2026    Card spend                        12,34,567.80           0.00          1,000.00 Dr',
                    '02/04/2026    Refund                                   0.00     1,234,567.80          5,000.00 Cr')
    assert [(r['debit'], r['credit'], r['balance']) for r in out] == [(123456780, None, -100000), (None, 123456780, 500000)]


def test_one_amount_column_direction_from_running_balance_and_unknown_left_for_review():
    head = 'Date          Description                       Amount          Balance'
    rows, opening, closing, _, _ = pdf_text.parse_lines([[head,
        '              Opening Balance                                     10,000.00',
        '01/04/2026    Shop                               500.00           9,500.00',
        '02/04/2026    Salary                           2,000.00          11,500.00']], max_rows=10)
    pdf_text._resolve_directions(rows, opening)
    out, *_ = pdf_text.finish(rows, opening, closing)
    assert [(r['debit'], r['credit']) for r in out] == [(50000, None), (None, 200000)]
    # Without a balance the direction cannot be proven: the row is kept, flagged, and blocks the import.
    head = 'Date          Description                       Amount          Balance'
    rows, opening, closing, _, _ = pdf_text.parse_lines([[head,
        '01/04/2026    Shop                               500.00           9,500.00',
        '03/04/2026    Mystery                            700.00']], max_rows=10)
    pdf_text._resolve_directions(rows, opening)
    out, opening, closing, source, order = pdf_text.finish(rows, opening, closing)
    parsed = {'rows': out, 'opening_paise': opening, 'closing_paise': closing, 'balance_source': source,
              'date_order': order, 'pages': 1, 'skipped_lines': 0}
    preview = pdf_text.preview(parsed, max_rows=10)
    assert not preview['ok'] and {e['code'] for e in preview['errors']} == {'unknown_direction'}
    assert [e['line'] for e in preview['errors']] == [1, 2]


def test_header_footer_and_summary_lines_are_skipped():
    out, opening, closing, source, _ = lines(
        'Example Co-operative Bank Ltd    Statement of Account',
        '01/04/2026    Shop                                 100.00                         900.00',
        'Page 1 of 2',
        HEAD,
        '02/04/2026    Pay                                               200.00          1,100.00',
        'Total                                              100.00         200.00',
        'This is a computer generated statement.')
    assert [(r['date'], r['description']) for r in out] == [('2026-04-01', 'Shop'), ('2026-04-02', 'Pay')]
    assert (opening, closing, source) == (100000, 110000, 'running_balance')


def test_ambiguous_day_month_is_flagged_for_confirmation():
    out, opening, closing, source, order = lines(
        '01/04/2026    Shop                                 100.00                         900.00',
        '02/04/2026    Pay                                               200.00          1,100.00')
    assert order == 'day_first_assumed'
    preview = pdf_text.preview({'rows': out, 'opening_paise': opening, 'closing_paise': closing,
                                'balance_source': source, 'date_order': order, 'pages': 1, 'skipped_lines': 0}, max_rows=10)
    assert preview['ok'] and preview['date_order_ambiguous'] is True and preview['date_order'] == 'day_first'


# ---- refusals ---------------------------------------------------------------------------------------------------
SCANNED = ("This PDF looks like a scanned image, so Advisor can't read the text. "
           "Download a text PDF or a CSV from your bank's net banking.")
LOCKED = ("This PDF is password-protected, so Advisor can't open it. Download a copy without a password, or a CSV, "
          "from your bank's net banking and upload that. Advisor never asks for or keeps PDF passwords.")
NO_TABLE = ("Advisor couldn't find a list of transactions in this PDF. It needs a table with a date, a description, "
            "the amounts and the balance. Upload the account statement PDF from your bank's net banking, or a CSV.")
BROKEN = ("Advisor couldn't open this file as a PDF. It may be damaged or incomplete. Download the statement again "
          "from your bank's net banking, or upload a CSV.")


@pytest.mark.parametrize('content,code,message', [
    (fx.image_only(), 'pdf_no_text', SCANNED),
    (fx.build('sbi', fx.sample_rows(OPENING, SPECS), encrypt='made-up-user-secret'), 'pdf_password_protected', LOCKED),
    (b'%PDF-1.7\n%made-up garbage, not a real PDF body\n' + bytes(range(256)) * 4, 'pdf_unreadable', BROKEN),
    (fx.text_only(['Dear Test Person A,', 'Your statement is ready on net banking.', 'Example Bank']), 'pdf_no_table', NO_TABLE),
], ids=['image-only', 'encrypted', 'garbage', 'no-table'])
def test_unreadable_pdfs_fail_with_plain_messages(content, code, message):
    with pytest.raises(ParseError, match=code):
        parse(content)
    assert extract_pdf(content) == {'ok': False, 'error_code': code}      # same answer from the sandboxed child
    assert pdf_message(code) == message


def test_page_and_size_limits(monkeypatch):
    made = fx.sample_rows(OPENING, [(i % 28, f'ROW {i}', '', 100, None) for i in range(6)])
    content = fx.build('hdfc', made, rows_per_page=2)
    with pytest.raises(ParseError, match='pdf_too_many_pages'):
        parse(content, max_pages=2)
    assert len(parse(content, max_pages=3)['rows']) == 6
    with pytest.raises(ParseError, match='file_too_large'):
        parse(content, max_bytes=len(content) - 1)
    with pytest.raises(ParseError, match='row_limit'):
        parse(content, max_rows=5)
    monkeypatch.setattr(config, 'STATEMENT_MAX_PAGES', 2)
    assert extract_pdf(content) == {'ok': False, 'error_code': 'pdf_too_many_pages'}
    assert pdf_message('pdf_too_many_pages') == ('This PDF has more than 2 pages. Download a shorter date range from '
                                                 'your bank, for example one to three months at a time.')
    monkeypatch.setattr(config, 'STATEMENT_MAX_BYTES', 1024 * 1024)
    assert pdf_message('file_too_large') == ('This PDF is larger than 1 MB. Download a shorter date range from your '
                                             'bank, for example one to three months at a time.')
    monkeypatch.setattr(config, 'STATEMENT_MAX_BYTES', len(content) - 1)
    assert extract_pdf(content) == {'ok': False, 'error_code': 'file_too_large'}


# ---- API, mirroring the mapped CSV tests ------------------------------------------------------------------------
EMAILS = frozenset({'pdf-owner@example.com', 'pdf-other@example.com', 'pdf-off@example.com', 'pdf-e2e@example.com'})


@pytest.fixture(autouse=True)
def synthetic_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'SYNTHETIC_STATEMENTS_ENABLED', True)
    monkeypatch.setattr(config, 'PRIVATE_STORAGE_ROOT', str(tmp_path / 'private'))
    monkeypatch.setattr(config, 'STORAGE_ACTIVE_KEY', 'v1')
    monkeypatch.setattr(config, 'STORAGE_KEYS_JSON', json.dumps({'v1': Fernet.generate_key().decode()}))


@pytest.fixture
def preview_on(monkeypatch):
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', True)
    monkeypatch.setattr(config, 'SIGNUP_INVITE_ONLY', True)
    monkeypatch.setattr(config, 'SIGNUP_ALLOWED_EMAILS', EMAILS)


def account(client, headers, token='PDF_A'):
    return client.post('/statement-accounts', headers=headers, json={'label': 'PDF account', 'token': token}).json()


def b64(content):
    return base64.b64encode(content).decode('ascii')


def test_flag_off_pdfs_are_refused_exactly_as_before(client):
    a = auth(client, 'pdf-off@example.com')
    acct = account(client, a)
    formats = client.get('/statement-formats', headers=a).json()
    assert (formats['pdf'], formats['max_pages'], formats['accepted_types']) == ('unsupported', 0, ['text/csv', 'text/plain'])
    path = f"/statement-accounts/{acct['id']}"
    assert client.post(path + '/pdf-preview', headers=a, json={'pdf_base64': b64(statement('sbi'))}).status_code == 404
    assert client.post(path + '/pdf-uploads', headers=a, json={'pdf_base64': b64(statement('sbi')), 'confirm': True,
                                                              'expected_rows': 5}).status_code == 404
    r = client.post(path + '/uploads', headers={**a, 'Content-Type': 'application/pdf'}, content=statement('sbi'))
    assert r.status_code == 415 and 'not supported' in r.json()['detail']
    assert client.get('/statement-imports', headers=a).json() == []


def test_flag_on_formats_and_raw_upload_points_to_the_pdf_option(client, db_engine, preview_on):
    from tests.test_w4_import_generic import _process_all
    a = auth(client, 'pdf-owner@example.com')
    acct = account(client, a)
    formats = client.get('/statement-formats', headers=a).json()
    assert (formats['pdf'], formats['max_pages']) == ('text_only', config.STATEMENT_MAX_PAGES)
    assert 'application/pdf' in formats['accepted_types'] and formats['ocr'] == 'disabled'
    r = client.post(f"/statement-accounts/{acct['id']}/uploads", headers={**a, 'Content-Type': 'application/pdf'},
                    content=statement('sbi'))
    assert r.status_code == 415 and 'Upload a CSV or PDF (tested formats)' in r.json()['detail']
    # Sent as text to the sample-format box, a PDF is still quarantined by the text parser, with a pointer.
    r = client.post(f"/statement-accounts/{acct['id']}/uploads", headers={**a, 'Content-Type': 'text/plain'},
                    content=b'%PDF-1.7 made-up')
    assert r.status_code == 202
    _process_all(db_engine)
    job = client.get('/statement-imports/' + r.json()['id'], headers=a).json()
    assert (job['state'], job['error_code']) == ('quarantined', 'unsupported_pdf')
    assert 'Upload a CSV or PDF (tested formats)' in job['error_message']


@pytest.mark.parametrize('content,code,message', [
    (fx.image_only(), 'pdf_no_text', SCANNED),
    (fx.build('sbi', fx.sample_rows(OPENING, SPECS), encrypt='made-up-user-secret'), 'pdf_password_protected', LOCKED),
    (b'%PDF-1.4 truncated', 'pdf_unreadable', BROKEN),
    (b'Date,Narration\n01/04/2026,not a pdf\n', 'pdf_unreadable', BROKEN),
], ids=['image-only', 'encrypted', 'garbage', 'not-a-pdf'])
def test_api_refusals_carry_the_plain_message(client, preview_on, content, code, message):
    a = auth(client, 'pdf-owner@example.com')
    path = f"/statement-accounts/{account(client, a)['id']}"
    r = client.post(path + '/pdf-preview', headers=a, json={'pdf_base64': b64(content)})
    assert r.status_code == 422 and r.json()['detail'] == {'code': code, 'message': message}
    assert client.get('/statement-imports', headers=a).json() == []


def test_api_size_limit_bad_base64_and_no_password_field(client, preview_on, monkeypatch):
    a = auth(client, 'pdf-owner@example.com')
    path = f"/statement-accounts/{account(client, a)['id']}"
    content = statement('icici')
    monkeypatch.setattr(config, 'STATEMENT_MAX_BYTES', len(content) - 1)
    r = client.post(path + '/pdf-preview', headers=a, json={'pdf_base64': b64(content)})
    assert r.status_code == 422 and r.json()['detail']['code'] == 'file_too_large'
    monkeypatch.setattr(config, 'STATEMENT_MAX_BYTES', 1024 * 1024)
    r = client.post(path + '/pdf-preview', headers=a, json={'pdf_base64': '***not base64***'})
    assert r.status_code == 422 and r.json()['detail']['code'] == 'pdf_unreadable'
    # A password is never accepted: unknown fields are refused outright.
    r = client.post(path + '/pdf-preview', headers=a, json={'pdf_base64': b64(content), 'password': 'x'})
    assert r.status_code == 422


def test_api_preview_then_confirmed_upload_flows_into_review_and_ledger(client, db_engine, preview_on):
    from tests.test_w4_import_generic import _process_all, _review_payload
    a, b = auth(client, 'pdf-e2e@example.com'), auth(client, 'pdf-other@example.com')
    acct = account(client, a)
    path = f"/statement-accounts/{acct['id']}"
    body = {'pdf_base64': b64(statement('kotak'))}
    preview = client.post(path + '/pdf-preview', headers=a, json=body)
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data['ok'] and data['row_count'] == 5 and 'all_rows' not in data
    assert (data['balance_check'], data['opening_paise'], data['closing_paise']) == ('verified', OPENING, CLOSING)
    assert [(r['posting_date'], r['description'], r['reference'], r['amount_paise']) for r in data['rows']] == [
        ('2026-04-01', 'UPI/123456789012/Grocery Mart/Sample', 'UPI001', -125050),
        ('2026-04-02', 'NEFT-SALARY EXAMPLE EMPLOYER PVT LTD MONTHLY PAY APR', 'NEFT991', 8500000),
        ('2026-04-03', 'ATM WDL SAMPLE NAGAR', None, -500000),
        ('2026-04-05', 'INTEREST CREDIT', None, 1234),
        ('2026-04-15', 'EMI LOAN 0001 SAMPLE FINANCE', 'ACH777', -1234567)]
    assert client.get('/statement-imports', headers=a).json() == []           # a preview stores nothing
    assert client.post(path + '/pdf-preview', headers=b, json=body).status_code == 404
    assert client.post(path + '/pdf-uploads', headers=a, json={**body, 'confirm': False, 'expected_rows': 5}).status_code == 422
    assert client.post(path + '/pdf-uploads', headers=a, json={**body, 'confirm': True, 'expected_rows': 4}).status_code == 409
    assert client.post(path + '/pdf-uploads', headers=b, json={**body, 'confirm': True, 'expected_rows': 5}).status_code == 404
    up = client.post(path + '/pdf-uploads', headers=a, json={**body, 'confirm': True, 'expected_rows': 5})
    assert up.status_code == 202, up.text
    import_id = up.json()['id']
    # The same upload again is the same document: deduplicated, not a second import.
    again = client.post(path + '/pdf-uploads', headers=a, json={**body, 'confirm': True, 'expected_rows': 5})
    assert again.status_code == 202 and again.json()['id'] == import_id
    _process_all(db_engine)
    job = client.get(f'/statement-imports/{import_id}', headers=a).json()
    assert job['state'] == 'needs_review' and job['error_code'] is None, job
    assert (job['start_date'], job['end_date'], job['difference_paise']) == ('2026-04-01', '2026-04-15', 0)
    assert (job['opening_paise'], job['closing_paise']) == (OPENING, CLOSING)
    staged = client.get(f'/statement-imports/{import_id}/rows', headers=a).json()
    assert [(r['posting_date'], r['amount_paise'], r['category']) for r in staged] == [
        ('2026-04-01', -125050, 'unknown'), ('2026-04-02', 8500000, 'unknown'), ('2026-04-03', -500000, 'unknown'),
        ('2026-04-05', 1234, 'unknown'), ('2026-04-15', -1234567, 'unknown')]
    # The stored source is the canonical text, not the PDF.
    stored = client.get(f"/statement-documents/{job['document_id']}/content", headers=a).content
    assert stored.startswith(b'SYNTHETIC-INR-v1,PDF_A,2026-04-01,2026-04-15,50000.00,116416.17\n')
    ok = client.post(f'/statement-imports/{import_id}/resume', headers=a, json=_review_payload(client, a, import_id))
    assert ok.status_code == 200, ok.text
    ledger = client.get('/ledger', headers=a).json()
    assert len(ledger) == 5


def test_api_rows_with_problems_block_the_upload(client, preview_on):
    a = auth(client, 'pdf-owner@example.com')
    path = f"/statement-accounts/{account(client, a)['id']}"
    made = fx.sample_rows(OPENING, [(0, 'Shop one', 'DUP1', 100, None), (1, 'Shop two', 'DUP1', 200, None)])
    body = {'pdf_base64': b64(fx.build('sbi', made, opening=OPENING, closing=made[-1]['balance']))}
    preview = client.post(path + '/pdf-preview', headers=a, json=body).json()
    assert not preview['ok'] and preview['errors'] == [{'line': 2, 'code': 'duplicate_reference'}]
    r = client.post(path + '/pdf-uploads', headers=a, json={**body, 'confirm': True, 'expected_rows': 1})
    assert r.status_code == 422 and r.json()['detail']['code'] == 'validation_failed'
    future = date.today() + timedelta(days=3)
    made = fx.sample_rows(OPENING, [(0, 'Future row', '', 100, None)], start=future)
    preview = client.post(path + '/pdf-preview', headers=a, json={'pdf_base64': b64(fx.build('hdfc', made))}).json()
    assert not preview['ok'] and preview['errors'][0]['code'] == 'future_date'
