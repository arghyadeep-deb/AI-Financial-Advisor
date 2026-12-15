"""PDF export of the latest saved analysis (owner's invite-only pilot preview only).

It prints what the Reports screen already shows: the latest saved, publication-checked result per
section (``AnalysisService.get_last``), with the same hiding rules when there is nothing to invest.
It never re-runs an analysis or a model. Off unless ``config.pilot_preview_active``.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException

from backend.core.config import config
from backend.core.limits import reserve

COMPONENT_LABEL = {'savings_rate': 'Savings rate', 'emergency_fund': 'Emergency fund', 'debt_ratio': 'EMIs vs income',
                   'investment_rate': 'Investments so far', 'credit_score': 'Credit score'}
STATUS_TEXT = {'complete': 'Complete', 'degraded': 'Partly rules-only', 'partial': 'Partial', 'failed': 'Failed'}
DISCLAIMER = ('Educational estimates from the information you entered. Not licensed investment, tax or '
              'credit advice. Projections are not promises.')


def enabled():
    if not config.pilot_preview_active:
        raise HTTPException(404, 'Resource not found.')


def capability(db, owner):
    """disabled | empty (no saved analysis) | data."""
    if not config.pilot_preview_active:
        return {'feature': 'analysis_export', 'state': 'disabled',
                'notice': 'Exporting an analysis is not available in this build.'}
    from backend.services.analysis_service import AnalysisService
    return {'feature': 'analysis_export', 'state': 'data' if AnalysisService(db).get_last(owner) else 'empty'}


def rupees(value: Any) -> str:
    """Rupee amount (number or numeric text) with Indian grouping; 'Not available' when unknown."""
    if value is None or isinstance(value, bool):
        return 'Not available'
    try:
        amount = Decimal(str(value).replace(',', ''))
    except InvalidOperation:
        return str(value)
    sign = '-' if amount < 0 else ''
    amount = abs(amount).quantize(Decimal('0.01'))
    whole, fraction = divmod(amount, 1)
    digits = str(int(whole))
    groups = [digits[-3:]]
    digits = digits[:-3]
    while digits:
        groups.insert(0, digits[-2:])
        digits = digits[:-2]
    text = sign + '₹' + ','.join(groups)
    return text + ('' if fraction == 0 else '.' + str(fraction)[2:4].ljust(2, '0'))


def paise_text(paise: Any) -> str:
    return 'Not available' if type(paise) is not int else rupees(Decimal(paise) / 100)


def tax_saving_text(saved: Any, tax: dict | None) -> str:
    """The analysis figure when it has one, else the saving from picking the lower regime in the saved tax estimate."""
    if saved is not None:
        return rupees(saved)
    if tax and tax.get('status') == 'estimate':
        diff = tax.get('difference_old_minus_new_paise')
        if tax.get('lower_regime') == 'same' or diff == 0:
            return '₹0: both regimes come to about the same (saved tax estimate)'
        if type(diff) is int:
            regime = 'old' if tax.get('lower_regime') == 'old' else 'new'
            return f'{paise_text(abs(diff))} a year by choosing the {regime} regime (saved tax estimate)'
    return 'Not available'


def _rupee(text: str) -> str:
    """'Rs 2,72,000' -> '₹2,72,000', matching the tables in the same report."""
    return re.sub(r'\bRs\.? ?(?=-?\d)', '₹', text)


def _mid_sentence(v: Any) -> str:
    """Lower a leading capital ("Switch" -> "switch") so it reads inside a sentence; acronyms stay."""
    t = str(v).strip()
    return t[0].lower() + t[1:] if len(t) > 1 and t[0].isupper() and t[1].islower() else t


def _text(item: Any) -> str:
    if isinstance(item, str):
        return _rupee(item)
    if isinstance(item, dict):
        if isinstance(item.get('area'), str):
            # An improvement area or a saving opportunity: say what it is, where you are, where to aim, how.
            now = item.get('current') or item.get('current_state')
            aim = item.get('target') or item.get('optimized_state')
            text = item['area'] + (': now ' + _mid_sentence(now) if now else '') + ('; aim for ' + _mid_sentence(aim) if aim else '') + '.'
            steps = [str(x).rstrip('.') for x in (item.get('action_steps') or item.get('steps') or []) if x]
            if steps:
                text += ' ' + '. '.join(steps) + '.'
            return _rupee(text)
        if isinstance(item.get('title'), str) and isinstance(item.get('summary'), str):
            return _rupee(item['title'] + ': ' + item['summary'])
        for key in ('title', 'action', 'text', 'description'):
            if isinstance(item.get(key), str):
                return _rupee(item[key])
    return '' if item is None else _rupee(str(item))


def _contribution_state(snap: dict) -> str:
    shortfall = snap.get('shortfall_paise')
    if type(shortfall) is int and shortfall > 0:
        return 'none'
    amount = snap.get('available_contribution_paise')
    if type(amount) is not int or amount < 0:
        return 'unknown'
    return 'none' if amount == 0 else 'available'


def _date(value: Any) -> str:
    if isinstance(value, datetime):
        stamp = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc).strftime('%d %b %Y')
    if isinstance(value, str) and value:
        try:
            return _date(datetime.fromisoformat(value.replace('Z', '+00:00')))
        except ValueError:
            return value
    return 'not recorded'


def export_pdf(db, owner) -> bytes:
    enabled()
    from backend.services.analysis_service import AnalysisService
    from backend.services.profile_service import ProfileService
    from backend.services import tax_suggestions_service
    last = AnalysisService(db).get_last(owner)
    if not last:
        raise HTTPException(404, 'No saved analysis yet. Run one from the dashboard first.')
    reserve(db, owner, 'exports', 1, config.EXPORT_DAILY_LIMIT)
    profile = ProfileService(db).get(owner)
    tax = tax_suggestions_service.saved_estimate(db, owner)
    content = render(last, profile, tax)
    db.commit()
    return content


def render(last: dict, profile: Any, tax: dict | None) -> bytes:
    from pathlib import Path
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle

    font_name = 'AnalysisReportDejaVuSans'
    if font_name not in pdfmetrics.getRegisteredFontNames():
        font = TTFont(font_name, str(Path(__file__).resolve().parents[1] / 'assets/fonts/DejaVuSans.ttf'))
        if 0x20B9 not in font.face.charToGlyph:
            raise RuntimeError('Analysis report font lacks the Indian rupee glyph.')
        pdfmetrics.registerFont(font)
    body = ParagraphStyle('AnBody', fontName=font_name, fontSize=9.5, leading=14, alignment=TA_LEFT,
                          spaceAfter=5, splitLongWords=True)
    muted = ParagraphStyle('AnMuted', parent=body, fontSize=8.5, textColor=colors.HexColor('#555555'))
    cell = ParagraphStyle('AnCell', parent=body, fontSize=8, leading=11, spaceAfter=0)
    heading = ParagraphStyle('AnHeading', parent=body, fontSize=13, leading=18, spaceBefore=14, spaceAfter=7,
                             keepWithNext=True)
    sub = ParagraphStyle('AnSub', parent=body, fontSize=10.5, leading=15, spaceBefore=6, keepWithNext=True)
    title = ParagraphStyle('AnTitle', parent=body, fontSize=20, leading=26, spaceAfter=6)
    story: list = []

    def para(value, style=body):
        return Paragraph(escape(_rupee(str(value))), style)

    def line(value, style=body):
        if value not in (None, ''):
            story.append(para(value, style))

    def bullets(items):
        for item in items or []:
            text = _text(item)
            if text:
                story.append(para('• ' + text))

    def table(header, rows, widths):
        data = [[para(h, cell) for h in header]] + [[para(c, cell) for c in row] for row in rows]
        t = LongTable(data, colWidths=widths, repeatRows=1, hAlign='LEFT')
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')),
            ('LINEBELOW', (0, 0), (-1, -1), 0.4, colors.HexColor('#cccccc')),
            ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
        story.append(t)
        story.append(Spacer(1, 6))

    res = last.get('results') or {}
    snap = last.get('snapshot') or {}
    nothing = _contribution_state(snap) != 'available'
    status = STATUS_TEXT.get(last.get('status'), 'Saved')

    line('Advisor analysis report', title)
    line(f"Latest saved analysis, run {_date(last.get('completed_at'))}. Status: {status}"
         + (' · out of date, run it again for current figures.' if last.get('stale') else '.'), muted)
    line(DISCLAIMER, muted)

    # Summary
    s = res.get('summary')
    line('Summary', heading)
    if s:
        k = s.get('key_numbers') or {}
        safe = snap.get('available_contribution_paise')
        table(['Key number', 'Value'], [
            ['Left after everyday expenses', rupees(k.get('monthly_surplus'))],
            *([['Left after expenses and EMIs', paise_text(max(0, snap['surplus_paise'] - snap['monthly_debt_payment_paise']))]]
              if type(snap.get('monthly_debt_payment_paise')) is int and snap['monthly_debt_payment_paise'] > 0
              and type(snap.get('surplus_paise')) is int else []),
            ['Monthly shortfall', rupees(k.get('monthly_shortfall'))],
            ['Safe to invest each month', paise_text(safe - safe % 100) if type(safe) is int and safe >= 0 else 'Not available'],
            ['Emergency fund gap', rupees(k.get('emergency_fund_gap'))],
            ['Annual tax saving', tax_saving_text(k.get('annual_tax_saving'), tax)],
        ], [250, 249])
        if nothing:
            line(snap.get('contribution_reason') or 'Nothing is left to invest each month after expenses and '
                 'debt payments, so investment suggestions are left out.')
        else:
            line(s.get('executive_summary'))
            from backend.services.output_guard import dedupe_steps
            steps = {'top_priorities': list(s.get('top_priorities') or []), 'quick_wins': list(s.get('quick_wins') or [])}
            dedupe_steps(steps)  # older saved analyses may still repeat a priority as a quick win
            if steps['top_priorities']:
                line('Top priorities', sub)
                bullets(steps['top_priorities'])
            if steps['quick_wins']:
                line('Quick wins', sub)
                bullets(steps['quick_wins'])
    else:
        line('No summary in the last saved analysis.', muted)

    # Health
    hl = res.get('health')
    line('Financial health', heading)
    if hl:
        score = hl.get('overall_score')
        line((f"Score: {score:g} / 100" if isinstance(score, (int, float)) else "Score: Not available / 100")
             + (f" · grade {hl.get('grade')}" if hl.get('grade') else ''))
        comps = hl.get('components') or {}
        if comps:
            rows = []
            for key, c in comps.items():
                c = c or {}
                unknown = c.get('value') == 'unknown' or c.get('score') is None
                rows.append([COMPONENT_LABEL.get(key, key.replace('_', ' ').capitalize()),
                             'Not provided' if unknown else str(c.get('value', '')),
                             str(c.get('benchmark', '') or ''),
                             '' if unknown else f"{c.get('score')} of {c.get('max', '')}".strip()])
            table(['Part', 'Yours', 'Target', 'Points'], rows, [130, 120, 130, 119])
        if not nothing:
            if hl.get('strengths'):
                line('Strengths', sub)
                bullets(hl.get('strengths'))
            if hl.get('improvement_areas'):
                line('To improve', sub)
                bullets(hl.get('improvement_areas'))
            if hl.get('detailed_warnings'):
                line('Warnings', sub)
                bullets(hl.get('detailed_warnings'))
            if hl.get('priority_actions'):
                line('Priority actions', sub)
                bullets(hl.get('priority_actions'))
    else:
        line('No health result in the last saved analysis.', muted)

    # Investment
    inv = res.get('investment')
    line('Investment plan', heading)
    if not inv:
        line('No investment result in the last saved analysis.', muted)
    elif nothing:
        line(snap.get('contribution_reason') or (inv.get('contribution') or {}).get('reason')
             or 'Nothing is left to invest each month, so there is no plan to show.')
    else:
        alloc = inv.get('portfolio_allocation') or {}
        gated = (inv.get('allocation_status') or {}).get('status') == 'gated'
        if gated:
            line((inv.get('allocation_status') or {}).get('reason'), muted)
        if alloc and not any(k.lower() == 'crypto' for k in alloc):
            line('Suggested split (set by fixed rules from your risk comfort and horizon)', sub)
            table(['Part', 'Share'], [[k.capitalize(), f'{v}%'] for k, v in alloc.items()], [250, 249])
        sip = inv.get('monthly_sip_plan') or []
        if sip:
            line('Monthly SIP breakdown', sub)
            table(['Instrument', 'Category', 'Per month', 'Why'],
                  [[_text(x.get('instrument')), _text(x.get('category')), rupees(x.get('monthly_amount')),
                    _text(x.get('rationale'))] for x in sip], [120, 90, 75, 214])
        lump = inv.get('lumpsum_suggestions') or []
        if lump:
            line('One-time suggestions', sub)
            bullets([f"{x.get('instrument')}: {rupees(x.get('amount'))}. {x.get('rationale') or ''}" for x in lump])
        picks = inv.get('stock_recommendations') or []
        if picks:
            line('Stock ideas (pilot preview, not a recommendation to buy)', sub)
            table(['Name', 'Share', 'Why'], [[x.get('name') or x.get('company') or x.get('symbol') or '',
                                             f"{x['allocation_percent']}%" if x.get('allocation_percent') is not None else '',
                                             x.get('rationale') or x.get('reason') or x.get('why_now') or '']
                                            for x in picks], [150, 60, 289])
        if inv.get('key_advice') and not gated:
            line('Key advice', sub)
            line(inv.get('key_advice'))
    if inv and inv.get('emergency_fund_status'):
        em = inv['emergency_fund_status']
        line('Emergency fund', sub)
        line(f"{em.get('current_months', '—')} of {em.get('target_months', '—')} months."
             + ('' if nothing else ' ' + (em.get('action') or '')))

    # Ways to improve
    o = res.get('optimizer')
    line('Ways to improve', heading)
    if nothing:
        line('Left out because nothing is left to invest each month.', muted)
    elif o and [x for x in (o.get('optimization_opportunities') or []) if _text(x)]:
        bullets(o.get('optimization_opportunities'))
    else:
        line('None found in the last saved analysis.', muted)

    # Growth outlook
    sim = res.get('simulation')
    line('Growth outlook', heading)
    if nothing:
        line('Left out because nothing is left to invest each month.', muted)
    elif not sim:
        line('No projection in the last saved analysis.', muted)
    elif (sim.get('projection') or {}).get('status') == 'unavailable':
        line('Projection not available. ' + ((sim.get('projection') or {}).get('reason') or ''))
    else:
        ct, ot = sim.get('current_trajectory') or {}, sim.get('optimized_trajectory') or {}
        rows = [[f'{y} years', rupees(ct.get(f'corpus_{y}yr')) if ct else '—', rupees(ot.get(f'corpus_{y}yr'))]
                for y in (5, 10, 20) if ot.get(f'corpus_{y}yr') is not None]
        if rows:
            table(['In', 'Current path', 'With this plan'], rows, [130, 185, 184])
        assumed = ', '.join(x for x in [
            f"{ot.get('annual_return_assumed')} a year with this plan" if ot.get('annual_return_assumed') else '',
            f"{ct.get('annual_return_assumed')} on the current path" if ct.get('annual_return_assumed') else ''] if x)
        line('Projection, not a promise.' + (f' Assumes {assumed}.' if assumed else '') + ' '
             + (sim.get('projection_label') or ''), muted)
        line(sim.get('key_insight'))

    # Tax (pilot preview)
    if tax:
        line('Tax estimate, FY 2026-27 (pilot preview)', heading)
        line(tax.get('label'), muted)
        if tax.get('status') == 'estimate':
            old, new = tax['old'], tax['new']
            table(['', 'New regime', 'Old regime'], [
                ['Income', paise_text(new['gross_income_paise']), paise_text(old['gross_income_paise'])],
                ['Deductions', paise_text(new['total_deductions_paise']), paise_text(old['total_deductions_paise'])],
                ['Taxable income', paise_text(new['taxable_income_paise']), paise_text(old['taxable_income_paise'])],
                ['Estimated tax with cess', paise_text(new['total_tax_paise']), paise_text(old['total_tax_paise'])],
            ], [170, 165, 164])
            for item in tax.get('suggestions') or []:
                line(item.get('title'), sub)
                line(item.get('detail'))
        else:
            bullets(tax.get('reasons'))

    # Sources
    line('Sources and assumptions', heading)
    from backend.services.finance_snapshot_service import missing_label, source_note
    missing = [missing_label(m) for m in snap.get('missing_inputs') or []]
    bullets([
        'Where the figures come from: ' + source_note(snap),
        'Emergency fund target: 6 months of declared expenses (fixed rule).',
        'Buffer: 10% of the amount left after expenses, debt payments and the reserve top-up is kept back (fixed rule).',
        ('Missing from the saved inputs: ' + ', '.join(missing) + '.') if missing else 'No missing inputs were recorded.',
        'Sections may come from different runs; each shows its latest saved result.',
    ])
    line(f"Calculation rules: {snap.get('rule_version') or 'not recorded'}. Profile revision "
         f"{last.get('profile_revision') if last.get('profile_revision') is not None else 'not recorded'}"
         + (f", current profile revision {profile.revision}" if profile is not None and getattr(profile, 'revision', None) else '')
         + f". Generated {datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC')}.", muted)

    stream = io.BytesIO()
    document = SimpleDocTemplate(stream, pagesize=A4, rightMargin=48, leftMargin=48, topMargin=42,
                                 bottomMargin=42, title='Advisor analysis report', author='Advisor')

    def footer(canvas, doc):
        canvas.setFont(font_name, 8)
        canvas.drawString(48, 24, 'Advisor analysis report · educational, not advice')
        canvas.drawRightString(A4[0] - 48, 24, f'Page {doc.page}')

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return stream.getvalue()
