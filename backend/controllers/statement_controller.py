from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, Query
from sqlalchemy.orm import Session
from backend.core.database import get_db
from backend.core.dependencies import get_current_user
from backend.core.config import config
from backend.core.background import read_statements_soon
from backend.models.models import User, StatementAccount, StatementDocument, StatementImport, StatementRow, LedgerEntry, LedgerCorrection
from backend.schemas.statements import AccountCreate, Operation, Review, Split, LinkCreate, ReportCreate
from backend.services import statement_service as service, monthly_report_service as reports
from backend.finance import ledger
from backend.finance.importers.registry import limits, pdf_active

router = APIRouter(tags=['Synthetic statements'])


@router.get('/statement-formats')
def formats(user: User = Depends(get_current_user)):
    return {**limits(), 'report_exports': {'supported': ['csv', 'pdf'], 'pdf': 'current_finalized_snapshot_only'}}


@router.post('/statement-accounts', status_code=201)
def account(payload: AccountCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = service.create_account(db, user.id, payload)
    return {'id': row.id, **payload.model_dump(), 'revision': row.revision}


@router.get('/statement-accounts')
def accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{'id': a.id, 'label': a.label, 'token': a.token, 'account_type': a.account_type,
             'revision': a.revision, 'link_revision': a.link_revision}
            for a in db.query(StatementAccount).filter_by(user_id=user.id).order_by(StatementAccount.id).limit(100)]


@router.get('/statement-accounts/vector')
def scope_vector(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reports.vector(db, user.id)


@router.post('/statement-accounts/{account_id}/uploads', status_code=202)
async def upload(account_id: str, request: Request, background: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.owned(db, StatementAccount, user.id, account_id)
    service.enabled()
    kind = request.headers.get('content-type', '').split(';')[0].strip().lower()
    if kind == 'application/pdf' and pdf_active():
        raise HTTPException(415, service.PDF_USE_PDF_IMPORT)
    if kind.startswith('image/') or kind in {'application/pdf'}:
        raise HTTPException(415, service.ERROR_MESSAGES_UNSUPPORTED)
    if kind not in {'text/csv', 'text/plain'}:
        raise HTTPException(415, 'Only CSV/text files are supported.')
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > config.STATEMENT_MAX_BYTES:
            raise HTTPException(413, 'Statement exceeds the configured byte limit.')
        data.extend(chunk)
    out = service.describe(service.upload(db, user.id, account_id, bytes(data)))
    background.add_task(read_statements_soon)
    return out


@router.get('/statement-imports')
def imports(user: User = Depends(get_current_user), db: Session = Depends(get_db), offset: int = Query(0, ge=0),
            account_id: str | None = None):
    query = db.query(StatementImport).filter_by(user_id=user.id)
    if account_id is not None:
        service.owned(db, StatementAccount, user.id, account_id)
        query = query.filter_by(account_id=account_id)
    return [service.describe(j) for j in query.order_by(StatementImport.created_at.desc(), StatementImport.id).offset(offset).limit(100)]


@router.get('/statement-imports/{import_id}')
def status(import_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.describe(service.owned(db, StatementImport, user.id, import_id))


@router.get('/statement-imports/{import_id}/rows')
def rows(import_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db),
         offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000)):
    job = service.owned(db, StatementImport, user.id, import_id)
    matches = ledger.candidates(db, user.id, job)
    source = ledger.source_rows(db, user.id, job.id)
    digest = ledger.review_digest(job, source)
    return [{'id': r.id, 'source_row': r.ordinal, 'posting_date': r.posting_date, 'amount_paise': r.amount_paise,
             'description': r.description, 'reference': r.reference, 'category': r.category,
             'classification_source': 'synthetic_user_assertion', 'candidate_entry_ids': matches.get(r.id, []),
             'review_digest': digest}
            for r in source[offset:offset+limit]]


@router.get('/statement-documents/{document_id}/content')
def document(document_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return Response(service.read_document(db, user.id, document_id), media_type='text/plain',
        headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="synthetic-statement.txt"',
                 'X-Content-Type-Options': 'nosniff'})


@router.post('/statement-imports/{import_id}/resume')
def resume(import_id: str, payload: Review, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ledger.publish(db, user.id, import_id, payload)


@router.post('/statement-imports/{import_id}/reverse')
def reverse(import_id: str, payload: Operation, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ledger.reverse(db, user.id, import_id, payload)


@router.post('/statement-imports/{import_id}/cancel')
def cancel(import_id: str, payload: Operation, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ledger.cancel(db, user.id, import_id, payload)


@router.post('/statement-imports/{import_id}/reprocess')
def reprocess(import_id: str, payload: Operation, background: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = ledger.reprocess(db, user.id, import_id, payload)
    background.add_task(read_statements_soon)
    return out


@router.get('/statement-imports/{import_id}/events')
def events(import_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db), offset: int = Query(0, ge=0)):
    service.owned(db, StatementImport, user.id, import_id)
    return [{'id': r.id, 'operation': r.payload['operation'], 'created_at': r.created_at, 'result': r.after}
            for r in db.query(LedgerCorrection).filter_by(user_id=user.id, target_id=import_id).order_by(LedgerCorrection.created_at, LedgerCorrection.id).offset(offset).limit(100)]


@router.get('/statement-imports/{import_id}/comparison')
def generation_comparison(import_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.generation_comparison(db, user.id, import_id)


@router.get('/ledger')
def entries(user: User = Depends(get_current_user), db: Session = Depends(get_db), offset: int = Query(0, ge=0)):
    return [{key: getattr(e, key) for key in ('id', 'account_id', 'posting_date', 'amount_paise', 'origin', 'components', 'revision', 'active')}
            for e in db.query(LedgerEntry).filter_by(user_id=user.id).order_by(LedgerEntry.id).offset(offset).limit(100)]


@router.post('/ledger/{entry_id}/splits')
def split(entry_id: str, payload: Split, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ledger.split(db, user.id, entry_id, payload)


@router.post('/ledger-links', status_code=201)
def link(payload: LinkCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ledger.confirm_link(db, user.id, payload)


@router.post('/ledger-links/{link_id}/reverse')
def reverse_link(link_id: str, payload: Operation, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ledger.reverse_link(db, user.id, link_id, payload)


@router.post('/monthly-reports', status_code=201)
def report(payload: ReportCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reports.create(db, user.id, payload)


@router.get('/monthly-reports')
def report_history(month: str | None = Query(default=None, pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),
                   offset: int = Query(0, ge=0), account_ids: list[str] | None = Query(default=None, min_length=1, max_length=50),
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.models.models import MonthlyReport
    query = db.query(MonthlyReport).filter_by(user_id=user.id)
    if month:
        query = query.filter_by(month=month)
    if account_ids is not None:
        if len(set(account_ids)) != len(account_ids):
            raise HTTPException(422, 'Repeated account in scope.')
        for identity in account_ids:
            service.owned(db, StatementAccount, user.id, identity)
    query = query.order_by(MonthlyReport.month.desc(), MonthlyReport.created_at.desc(), MonthlyReport.id.desc())
    if account_ids is None:
        selected = query.offset(offset).limit(100)
    else:
        # Filter before pagination. JSON snapshots are immutable; use the same
        # exact account set regardless of caller ordering on SQLite and Postgres.
        from itertools import islice
        scope = sorted(account_ids)
        selected = islice((r for r in query.yield_per(100) if sorted(r.snapshot['account_ids']) == scope), offset, offset + 100)
    return [reports.read(db, user.id, r.id) for r in selected]


@router.get('/monthly-reports/{report_id}/transactions')
def report_evidence(report_id: str, offset: int = Query(0, ge=0), category: str | None = None,
                    budget_category: str | None = None, account_id: str | None = None, metric: str | None = None,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = reports.read(db, user.id, report_id)
    rows = report['snapshot']['sources']
    if metric is not None:
        if metric not in report['snapshot']['metrics'] or not metric.endswith('_paise'):
            raise HTTPException(422, 'Unknown monetary report metric.')
        if category is not None or budget_category is not None or account_id is not None:
            raise HTTPException(422, 'Metric evidence uses the complete snapshot scope; remove row filters.')
    if account_id is not None:
        service.owned(db, StatementAccount, user.id, account_id)
        if account_id not in report['snapshot']['account_ids']:
            raise HTTPException(422, 'Account is outside this report scope.')
        rows = [r for r in rows if r['account_id'] == account_id]
    if category:
        rows = [r for r in rows if any(c['category'] == category for c in r['components'])]
    if budget_category:
        rows = [r for r in rows if any(c.get('budget_category') == budget_category for c in r['components'])]
    return {'report_id': report_id, 'stale': report['stale'], 'sources': rows[offset:offset+100],
            'total_sources': len(rows), 'next_offset': offset+100 if offset+100 < len(rows) else None,
            'metric': None if metric is None else {'id': metric,
                'value_paise': report['snapshot']['metrics'][metric],
                'evidence_scope': 'complete_snapshot', 'rule_version': report['rule_version']},
            'links': report['snapshot'].get('links', []),
            'out_of_scope_link_ids': report['snapshot'].get('out_of_scope_link_ids', []),
            'restatement': report['snapshot'].get('restatement')}


@router.get('/monthly-reports/{report_id}')
def read_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reports.read(db, user.id, report_id)


@router.get('/monthly-reports/{report_id}/export.csv')
def export(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return Response(reports.export_csv(db, user.id, report_id), media_type='text/csv',
        headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="monthly-report.csv"',
                 'X-Content-Type-Options': 'nosniff'})


@router.get('/monthly-reports/{report_id}/export')
def export_format(report_id: str, format: Literal['csv', 'pdf'] = 'csv',
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if format == 'pdf':
        return Response(reports.export_pdf(db, user.id, report_id), media_type='application/pdf',
            headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="monthly-report.pdf"',
                     'X-Content-Type-Options': 'nosniff'})
    return export(report_id, user, db)


@router.get('/monthly-reports/{report_id}/export.pdf')
def export_pdf(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return export_format(report_id, 'pdf', user, db)
