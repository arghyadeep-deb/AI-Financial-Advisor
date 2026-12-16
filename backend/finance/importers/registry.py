from backend.core.config import config

FORMAT_ID = 'synthetic-inr-v1'
PARSER_VERSION = 'synthetic.v1'
CATEGORIES = frozenset({'unknown', 'income', 'purchase', 'fee', 'interest', 'loan_principal',
    'borrowing', 'investment', 'disposal', 'withdrawal', 'transfer', 'card_settlement',
    'refund', 'reimbursement', 'unsplit_debt'})
CREDIT = frozenset({'income', 'borrowing', 'disposal', 'refund', 'reimbursement'})
DEBIT = frozenset({'purchase', 'fee', 'interest', 'loan_principal', 'investment', 'unsplit_debt'})


def pdf_active():
    """Text-PDF statements: on while config.pdf_statements_active (not tied to the invite list). Off: refused as before."""
    return bool(config.pdf_statements_active)


def limits():
    pdf = pdf_active()
    return {'enabled': config.statement_import_active,
        'synthetic_only': not config.STATEMENT_IMPORT_ENABLED, 'formats': [FORMAT_ID], 'account_types': ['synthetic_debit'],
        'max_bytes': config.STATEMENT_MAX_BYTES, 'max_rows': config.STATEMENT_MAX_ROWS,
        'max_pages': config.STATEMENT_MAX_PAGES if pdf else 0, 'timeout_seconds': config.STATEMENT_TIMEOUT_SECONDS,
        'pdf': 'text_only' if pdf else 'unsupported', 'ocr': 'disabled', 'scanner': 'synthetic_text_allowlist',
        'accepted_types': ['text/csv', 'text/plain'] + (['application/pdf'] if pdf else []),
        'source_retention_days': config.SOURCE_RETENTION_DAYS, 'categories': sorted(CATEGORIES)}


ERROR_MESSAGES = {
    'unsupported_pdf': 'PDF statements are not supported yet. Export a CSV from your bank instead.',
    'unsupported_scanned_or_image': 'Scanned documents and photos are not supported yet. Export a CSV from your bank instead. Nothing was sent to any outside service.',
    'quarantined_scan': 'The file was held back because it failed the safety check.',
    'file_too_large': 'The file is larger than the allowed size.',
    'row_limit': 'The file has more rows than the allowed maximum.',
    'unsupported_format': 'This file is not in a supported layout. Use the column mapping option for a CSV.',
    'balance_mismatch': 'Opening balance plus the rows does not equal the closing balance. Review before accepting.',
    'unverified_balance': 'No balances were provided, so totals could not be checked. Review before accepting.',
    'account_mismatch': 'The file belongs to a different account.',
}

# Text-PDF statements (pilot preview). Plain English; the page and size figures are filled in from config.
PDF_ERROR_MESSAGES = {
    'pdf_no_text': "This PDF looks like a scanned image, so Advisor can't read the text. "
                   "Download a text PDF or a CSV from your bank's net banking.",
    'pdf_password_protected': "This PDF is password-protected, so Advisor can't open it. Download a copy without a "
                              "password, or a CSV, from your bank's net banking and upload that. Advisor never asks for "
                              "or keeps PDF passwords.",
    'pdf_no_table': "Advisor couldn't find a list of transactions in this PDF. It needs a table with a date, a "
                    "description, the amounts and the balance. Upload the account statement PDF from your bank's "
                    "net banking, or a CSV.",
    'pdf_unreadable': "Advisor couldn't open this file as a PDF. It may be damaged or incomplete. Download the "
                      "statement again from your bank's net banking, or upload a CSV.",
    'pdf_too_many_pages': "This PDF has more than {pages} pages. Download a shorter date range from your bank, "
                          "for example one to three months at a time.",
    'file_too_large': "This PDF is larger than {size}. Download a shorter date range from your bank, "
                      "for example one to three months at a time.",
    'row_limit': "This PDF has more than {rows} transactions. Download a shorter date range from your bank.",
    'parser_timeout': "This PDF took too long to read. Download a shorter date range from your bank and try again.",
    'parser_output_limit': "This PDF took too long to read. Download a shorter date range from your bank and try again.",
    'parser_failure': "Advisor couldn't read this PDF. Download the statement again from your bank, or upload a CSV.",
    'unsupported_archive': "This file isn't a PDF. Upload the statement PDF or a CSV from your bank.",
    'quarantined_scan': 'The safety check rejected the file. Nothing was saved. Upload a different copy of the statement.',
}


def pdf_message(code):
    size = config.STATEMENT_MAX_BYTES
    size_text = f'{size / (1024 * 1024):g} MB' if size >= 1024 * 1024 else f'{max(1, size // 1024)} KB'
    template = PDF_ERROR_MESSAGES.get(code, PDF_ERROR_MESSAGES['parser_failure'])
    return template.format(pages=config.STATEMENT_MAX_PAGES, size=size_text, rows=config.STATEMENT_MAX_ROWS)
