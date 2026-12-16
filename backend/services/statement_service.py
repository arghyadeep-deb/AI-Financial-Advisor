"""Owned document/job transitions over the existing outbox. Synthetic-only gate."""
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from backend.core.config import config
from backend.core.limits import reserve
from backend.finance.storage import configured_storage
from backend.models.models import (StatementAccount, StatementDocument, StatementImport,
                                    StatementRow, WorkItem, utcnow)
from backend.workers import queue


ERROR_MESSAGES_UNSUPPORTED = ('Scanned documents and photos are not supported yet. Export a CSV from your bank instead. '
                             'Nothing was sent to any outside service. '
                             'This pilot accepts fictional data only; no real bank layout is approved.')

PDF_USE_PDF_IMPORT = ('This upload box takes the sample text format only. To import a PDF statement, use '
                      '"Upload a CSV or PDF (tested formats)" on this page.')

# API presentation belongs here; parser error codes remain stable and never expose
# raw file contents, exception text, filesystem paths or provider details.
ERROR_MESSAGES = {
    'balance_mismatch': 'Opening balance plus posted rows does not equal the closing balance. Confirmation is blocked. Upload a corrected source file.',
    'account_mismatch': 'The source token does not match the selected account. Confirmation is blocked. Select the correct account or upload a corrected fictional source file.',
    'unsupported_pdf': 'PDF imports are unavailable. Use the documented synthetic CSV/text layout with fictional data.',
    'unsupported_columns': 'The CSV columns do not match the documented layout. Use CSV mapping preview with fictional data or correct the header.',
    'invalid_date': 'A date is invalid. Correct the file using YYYY-MM-DD dates and upload it again.',
    'invalid_period': 'The statement period is invalid or in the future. Correct the start and end dates and upload again.',
    'missing_balance': 'Provide both opening and closing balances, or leave both unknown. Correct the file and upload again.',
    'invalid_row': 'A row has missing or invalid fields. Check dates, description, exact nonzero amounts and categories, then upload again.',
    'out_of_period': 'A transaction falls outside the stated period. Correct the source period or transaction date and upload again.',
    'invalid_direction': 'A category conflicts with the signed amount. Correct the source category and upload again.',
    'duplicate_reference': 'A transaction reference appears more than once. Correct the source references and upload again.',
    'empty_statement': 'No transaction rows were found. Supply at least one valid posted row and upload again.',
    'invalid_statement': 'The statement could not be parsed. Check UTF-8 CSV structure, dates and exact amounts with at most two decimals, then upload again.',
    'scanner_unavailable': 'The safety check is unavailable. Nothing was published. Reprocess when the safety check is available.',
    'scanner_timeout': 'The safety check exceeded its time limit. Nothing was published. Try a smaller supported file.',
    'quarantined_scan': 'The safety check rejected the file. Nothing was published. Supply a safe replacement file.',
    'parser_timeout': 'Statement processing exceeded the time limit. Nothing was published. Try a smaller supported file.',
    'parser_output_limit': 'Statement processing exceeded its output limit. Nothing was published. Try a smaller supported file.',
    'parser_failure': 'Statement processing failed. Nothing was published. Check the supported layout before reprocessing or replacing the file.',
    'parser_version_changed': 'The parser version changed during processing. Nothing was published. Reprocess to review the new extraction.',
    'source_unavailable': 'The source file is unavailable or expired. Nothing was published. Upload a replacement supported file.',
}


def enabled():
    if not config.statement_import_active:
        raise HTTPException(503, 'Statement import is switched off.')


def owned(db, model, owner, identity):
    row = db.query(model).filter_by(user_id=owner, id=identity).first()
    if row is None:
        raise HTTPException(404, 'Resource not found.')
    return row


def create_account(db, owner, payload):
    enabled()
    if payload.account_type == 'synthetic_cash':
        from backend.finance.ledger import manual_enabled
        manual_enabled()
    from backend.finance.ledger import lock_owner
    lock_owner(db, owner, bump=False)
    row = StatementAccount(id=str(uuid4()), user_id=owner, **payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, 'Account token already exists.') from exc
    return row


def upload(db, owner, account_id, content):
    enabled()
    account = owned(db, StatementAccount, owner, account_id)
    if account.account_type != 'synthetic_debit':
        raise HTTPException(422, 'Cash accounts accept manual evidence only.')
    if not content or len(content) > config.STATEMENT_MAX_BYTES:
        raise HTTPException(413, 'Empty or oversized statement.')
    from backend.finance.importers.mapped import MAGIC
    if any(content.startswith(m) for m in MAGIC if m != b'%PDF'):
        raise HTTPException(422, ERROR_MESSAGES_UNSUPPORTED)
    digest = sha256(content).hexdigest()
    existing = db.query(StatementDocument).filter_by(user_id=owner, account_id=account.id, digest=digest).first()
    if existing:
        return db.query(StatementImport).filter_by(user_id=owner, document_id=existing.id).order_by(StatementImport.generation.desc()).first()
    storage = configured_storage()
    document_id = str(uuid4())
    from backend.finance.ledger import lock_owner
    lock_owner(db, owner, bump=False)
    # Expiry is not erasure: count expired/held bytes until cleanup removed them.
    stored = sum(d.size for d in db.query(StatementDocument).filter_by(user_id=owner)
                 if storage.exists(owner, d.storage_key))
    if stored + len(content) > config.SOURCE_STORAGE_LIMIT_BYTES:
        raise HTTPException(429, 'Source storage limit reached.', headers={'Retry-After': '86400'})
    reserve(db, owner, 'uploads', 1, config.UPLOAD_DAILY_LIMIT)
    reserve(db, owner, 'storage_bytes', len(content), config.STORAGE_DAILY_BYTES)
    reserve(db, owner, 'jobs', 1, config.UPLOAD_DAILY_LIMIT)
    document = StatementDocument(id=document_id, user_id=owner, account_id=account.id,
        digest=digest, storage_key=document_id, size=len(content),
        expires_at=utcnow() + timedelta(days=config.SOURCE_RETENTION_DAYS))
    try:
        storage.put(owner, document_id, content)
        db.add(document)
        db.flush()
        work = queue.enqueue(db, owner, 'statement:' + document_id + ':1', 'statement')
        from backend.finance.importers.registry import PARSER_VERSION
        row = StatementImport(id=str(uuid4()), user_id=owner, account_id=account.id,
                              document_id=document_id, work_id=work.id, parser_version=PARSER_VERSION)
        db.add(row)
        db.commit()
        return row
    except Exception as exc:
        db.rollback()
        storage.delete(owner, document_id)
        if isinstance(exc, IntegrityError):
            existing = db.query(StatementDocument).filter_by(user_id=owner, account_id=account.id, digest=digest).first()
            if existing:
                return db.query(StatementImport).filter_by(document_id=existing.id).order_by(StatementImport.generation.desc()).first()
        raise


def read_document(db, owner, document_id):
    row = owned(db, StatementDocument, owner, document_id)
    if row.expires_at <= utcnow():
        raise HTTPException(410, 'Source document expired.')
    return configured_storage().get(owner, row.storage_key)


def process_claimed(db, work_id, fence, *, scanner_available=True, scanner=None):
    """Parse outside DB transaction, then fenced atomic stage/checkpoint publication."""
    from backend.workers.parser_runtime import extract
    work = db.get(WorkItem, work_id)
    if not work or work.kind != 'statement':
        raise ValueError('Unsupported work')
    job = db.query(StatementImport).filter_by(work_id=work_id, user_id=work.user_id).one()
    job_id, owner = job.id, job.user_id
    if job.state != 'queued':
        queue.complete(db, work_id, fence, lambda *_: None)
        return
    try:
        content = read_document(db, owner, job.document_id)
        options = {'scanner_available': scanner_available}
        if scanner is not None:
            options['scanner'] = scanner
        result = extract(content, **options)
    except (HTTPException, ValueError, OSError):
        result = {'ok': False, 'error_code': 'source_unavailable'}
    db.rollback()  # no open read transaction across publication lock

    def stage(db, owner):
        from backend.finance.ledger import lock_owner
        lock_owner(db, owner, bump=False)
        current = owned(db, StatementImport, owner, job_id)
        db.refresh(current)
        if current.state != 'queued':
            return
        current.revision += 1
        current.checkpoint = 'reconciled' if result['ok'] else 'quarantined'
        if not result['ok']:
            current.state, current.error_code = 'quarantined', result['error_code']
            return
        data = result['parsed']
        if data.get('parser_version') != current.parser_version:
            current.state, current.error_code = 'quarantined', 'parser_version_changed'
            return
        account = owned(db, StatementAccount, owner, current.account_id)
        if data['account_token'] != account.token:
            current.state, current.error_code = 'needs_review', 'account_mismatch'
            return
        for field in ('start_date', 'end_date', 'opening_paise', 'closing_paise', 'difference_paise'):
            setattr(current, field, data[field])
        for fields in data['rows']:
            db.add(StatementRow(id=str(uuid4()), user_id=owner, import_id=current.id, **fields))
        current.state = 'needs_review'
        current.error_code = 'balance_mismatch' if data['difference_paise'] not in (None, 0) else 'unverified_balance' if data['difference_paise'] is None else None
    queue.complete(db, work_id, fence, stage)


def describe(job):
    from backend.finance.importers.registry import ERROR_MESSAGES as parser_messages
    out = {key: getattr(job, key) for key in ('id', 'account_id', 'document_id', 'work_id', 'generation',
        'revision', 'state', 'checkpoint', 'parser_version', 'error_code', 'start_date', 'end_date',
        'opening_paise', 'closing_paise', 'difference_paise', 'business_commit_id')}
    # When it was uploaded, so a file whose dates were never read can still be told apart ("uploaded 15 Dec").
    out['created_at'] = job.created_at.isoformat() if getattr(job, 'created_at', None) else None
    from backend.finance.importers.registry import pdf_active
    if job.error_code == 'unsupported_pdf' and pdf_active():
        out['error_message'] = PDF_USE_PDF_IMPORT
    else:
        out['error_message'] = (ERROR_MESSAGES.get(job.error_code) or parser_messages.get(job.error_code) or
            'Statement processing stopped. Nothing was published. Check the supported layout and upload a corrected file.') if job.error_code else None
    actions = {'queued': ['cancel'], 'needs_review': ['resume', 'cancel'],
        'quarantined': ['cancel', 'reprocess'], 'completed': ['reverse'],
        'cancelled': ['reprocess'], 'reversed': ['reprocess']}
    out['allowed_actions'] = list(actions.get(job.state, []))
    if job.error_code in {'balance_mismatch', 'account_mismatch'} and 'resume' in out['allowed_actions']:
        out['allowed_actions'].remove('resume')
    return out


def generation_comparison(db, owner, identity):
    """Inspect parser changes before publication; never authorize a match from them."""
    job = owned(db, StatementImport, owner, identity)
    previous = db.query(StatementImport).filter(StatementImport.user_id == owner,
        StatementImport.document_id == job.document_id, StatementImport.generation < job.generation).order_by(
        StatementImport.generation.desc()).first()
    def rows(import_id):
        return [{key: getattr(r, key) for key in ('ordinal', 'posting_date', 'amount_paise', 'description', 'reference', 'category')}
                for r in db.query(StatementRow).filter_by(user_id=owner, import_id=import_id).order_by(StatementRow.ordinal)]
    old, new = rows(previous.id) if previous else [], rows(job.id)
    def summary(value):
        return {key: getattr(value, key) for key in ('start_date', 'end_date', 'opening_paise',
            'closing_paise', 'difference_paise')} if value else None
    old_summary, new_summary = summary(previous), summary(job)
    extracted = job.state != 'queued' and bool(new)
    return {'import_id': job.id, 'revision': job.revision, 'previous_import_id': previous.id if previous else None,
        'parser_version': job.parser_version, 'previous_parser_version': previous.parser_version if previous else None,
        'state': 'awaiting_extraction' if job.state == 'queued' else 'extraction_unavailable' if not extracted else 'review_required' if previous else 'baseline',
        'facts_changed': (old != new or old_summary != new_summary) if previous and extracted else None,
        'previous_summary': old_summary, 'current_summary': new_summary,
        'previous_rows': old, 'current_rows': new,
        'authority': 'comparison_only; use_revision_checked_review_and_ledger_corrections'}
