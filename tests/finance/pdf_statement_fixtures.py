"""Made-up bank-statement PDFs for the PDF import tests. Built with reportlab at test time.

Every name, number and amount here is invented. The layouts only copy the *column order* that
common Indian statements use (SBI, HDFC, ICICI, Axis, Kotak style); no real bank's design, logo
or wording is reproduced, and no real person or account appears.
"""
import io
from datetime import date

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

MONTH = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def indian(paise):
    """1,23,456.78 grouping (Indian lakh/crore commas)."""
    rupees, cents = divmod(abs(paise), 100)
    text = str(rupees)
    if len(text) > 3:
        head, tail = text[:-3], text[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        text = ','.join(groups + [tail])
    return f'{text}.{cents:02d}'


def fmt_date(day, style):
    if style == 'dd/mm/yyyy':
        return day.strftime('%d/%m/%Y')
    if style == 'dd-mm-yyyy':
        return day.strftime('%d-%m-%Y')
    if style == 'dd/mm/yy':
        return day.strftime('%d/%m/%y')
    if style == 'dd mon yyyy':
        return f'{day.day:02d} {MONTH[day.month - 1]} {day.year}'
    if style == 'dd-mon-yy':
        return f'{day.day:02d}-{MONTH[day.month - 1]}-{day.year % 100:02d}'
    raise ValueError(style)


# Each column: (header text, x position, 'l' or 'r' alignment, cell function(row, layout) -> str)
def _date(row, lay):
    return fmt_date(row['date'], lay['date_style'])


def _value_date(row, lay):
    return fmt_date(row.get('value_date') or row['date'], lay['date_style'])


def _debit(row, lay):
    return indian(row['debit']) if row.get('debit') else ''


def _credit(row, lay):
    return indian(row['credit']) if row.get('credit') else ''


def _balance(row, lay):
    return indian(row['balance'])


def _balance_cr(row, lay):
    return indian(row['balance']) + ('(Dr)' if row['balance'] < 0 else '(Cr)')


def _desc(row, lay):
    return row['description']


def _ref(row, lay):
    return row.get('reference', '')


def _amount(row, lay):
    return indian(row.get('debit') or row.get('credit'))


def _amount_marked(row, lay):
    return _amount(row, lay) + (' Dr' if row.get('debit') else ' Cr')


def _drcr(row, lay):
    return 'DR' if row.get('debit') else 'CR'


LAYOUTS = {
    # SBI style: Txn Date | Value Date | Description | Ref No./Cheque No. | Debit | Credit | Balance
    'sbi': {'date_style': 'dd mon yyyy', 'size': landscape(A4), 'columns': [
        ('Txn Date', 30, 'l', _date), ('Value Date', 105, 'l', _value_date), ('Description', 180, 'l', _desc),
        ('Ref No./Cheque No.', 420, 'l', _ref), ('Debit', 620, 'r', _debit), ('Credit', 700, 'r', _credit),
        ('Balance', 800, 'r', _balance)]},
    # HDFC style: Date | Narration | Chq./Ref.No. | Value Dt | Withdrawal Amt. | Deposit Amt. | Closing Balance
    'hdfc': {'date_style': 'dd/mm/yy', 'size': landscape(A4), 'columns': [
        ('Date', 30, 'l', _date), ('Narration', 90, 'l', _desc), ('Chq./Ref.No.', 380, 'l', _ref),
        ('Value Dt', 500, 'l', _value_date), ('Withdrawal Amt.', 640, 'r', _debit), ('Deposit Amt.', 720, 'r', _credit),
        ('Closing Balance', 810, 'r', _balance)]},
    # ICICI style: S No. | Transaction Date | Value Date | Cheque Number | Transaction Remarks | Withdrawal | Deposit | Balance
    'icici': {'date_style': 'dd/mm/yyyy', 'size': landscape(A4), 'serial': True, 'columns': [
        ('S No.', 30, 'l', lambda r, l: str(r['serial'])), ('Transaction Date', 70, 'l', _date),
        ('Value Date', 160, 'l', _value_date), ('Cheque Number', 240, 'l', _ref), ('Transaction Remarks', 330, 'l', _desc),
        ('Withdrawal Amount (INR)', 640, 'r', _debit), ('Deposit Amount (INR)', 730, 'r', _credit),
        ('Balance (INR)', 815, 'r', _balance)]},
    # Axis style: Tran Date | Chq No | Particulars | Debit | Credit | Balance | Init. Br
    'axis': {'date_style': 'dd-mm-yyyy', 'size': landscape(A4), 'columns': [
        ('Tran Date', 30, 'l', _date), ('Chq No', 110, 'l', _ref), ('Particulars', 190, 'l', _desc),
        ('Debit', 560, 'r', _debit), ('Credit', 640, 'r', _credit), ('Balance', 730, 'r', _balance),
        ('Init. Br', 760, 'l', lambda r, l: '0417')]},
    # Kotak style: Date | Narration | Chq/Ref No | Amount | Dr / Cr | Balance (balance carries (Cr)/(Dr))
    'kotak': {'date_style': 'dd-mon-yy', 'size': landscape(A4), 'columns': [
        ('Date', 30, 'l', _date), ('Narration', 100, 'l', _desc), ('Chq/Ref No', 400, 'l', _ref),
        ('Amount', 600, 'r', _amount), ('Dr / Cr', 630, 'l', _drcr), ('Balance', 790, 'r', _balance_cr)]},
    # One amount column with a Dr/Cr suffix, no separate marker column, portrait page.
    'amount_drcr': {'date_style': 'dd/mm/yyyy', 'size': A4, 'columns': [
        ('Date', 30, 'l', _date), ('Particulars', 100, 'l', _desc), ('Amount (Rs.)', 450, 'r', _amount_marked),
        ('Balance (Rs.)', 560, 'r', _balance)]},
}


def sample_rows(opening, specs, start=date(2026, 4, 1)):
    """specs: (day offset, description, reference, debit paise, credit paise). Running balance filled in."""
    from datetime import timedelta
    rows, balance = [], opening
    for serial, (offset, description, reference, debit, credit) in enumerate(specs, 1):
        balance += (credit or 0) - (debit or 0)
        rows.append({'date': start + timedelta(days=offset), 'description': description, 'reference': reference,
                     'debit': debit, 'credit': credit, 'balance': balance, 'serial': serial})
    return rows


def build(layout, rows, *, opening=None, closing=None, rows_per_page=None, wrap=None, encrypt=None,
          furniture=True, title='Statement of Account'):
    """A statement PDF. ``wrap`` maps a row index to a continuation line printed under the description."""
    lay = LAYOUTS[layout]
    width, height = lay['size']
    out = io.BytesIO()
    pdf = canvas.Canvas(out, pagesize=lay['size'], encrypt=encrypt)
    pdf.setFont('Helvetica', 8)
    chunks = [rows[i:i + rows_per_page] for i in range(0, len(rows), rows_per_page)] if rows_per_page else [rows]
    description_x = next(x for label, x, _, cell in lay['columns'] if cell is _desc)
    total = len(chunks)
    for number, chunk in enumerate(chunks, 1):
        y = height - 40
        if furniture:
            pdf.drawString(30, y, f'Example Co-operative Bank Ltd    {title}')
            y -= 14
            pdf.drawString(30, y, 'Account Holder: Test Person A    Account No: XXXXXXXX0000    Branch: Sample Nagar')
            y -= 14
            if number == 1:
                pdf.drawString(30, y, 'Statement period: 01/04/2026 to 30/04/2026')
                y -= 14
        y -= 6
        for label, x, align, _ in lay['columns']:
            (pdf.drawRightString if align == 'r' else pdf.drawString)(x, y, label)
        y -= 16
        if number == 1 and opening is not None:
            pdf.drawString(description_x, y, 'Opening Balance')
            last_x = lay['columns'][-1][1] if lay['columns'][-1][2] == 'r' else lay['columns'][-2][1]
            pdf.drawRightString(last_x, y, indian(opening))
            y -= 14
        for row in chunk:
            for label, x, align, cell in lay['columns']:
                text = cell(row, lay)
                if text:
                    (pdf.drawRightString if align == 'r' else pdf.drawString)(x, y, text)
            y -= 12
            extra = (wrap or {}).get(rows.index(row))
            if extra:
                pdf.drawString(description_x, y, extra)
                y -= 12
            y -= 2
        if number == total and closing is not None:
            pdf.drawString(description_x, y, 'Closing Balance')
            last_x = lay['columns'][-1][1] if lay['columns'][-1][2] == 'r' else lay['columns'][-2][1]
            pdf.drawRightString(last_x, y, indian(closing))
            y -= 14
        if furniture:
            pdf.drawString(30, 40, 'This is a computer generated statement and does not need a signature.')
            pdf.drawRightString(width - 30, 25, f'Page {number} of {total}')
        pdf.showPage()
    pdf.save()
    return out.getvalue()


def image_only():
    """A one-page PDF whose only content is a picture of text: what a scanned statement looks like."""
    from PIL import Image, ImageDraw
    picture = Image.new('RGB', (600, 200), 'white')
    ImageDraw.Draw(picture).text((20, 80), '01/04/2026  SAMPLE SCAN  1,000.00', fill='black')
    buffer = io.BytesIO()
    picture.save(buffer, format='PNG')
    buffer.seek(0)
    from reportlab.lib.utils import ImageReader
    out = io.BytesIO()
    pdf = canvas.Canvas(out, pagesize=A4)
    pdf.drawImage(ImageReader(buffer), 40, 500, width=500, height=170)
    pdf.showPage()
    pdf.save()
    return out.getvalue()


def text_only(lines):
    """A text PDF with no transaction table (a letter)."""
    out = io.BytesIO()
    pdf = canvas.Canvas(out, pagesize=A4)
    y = 800
    for line in lines:
        pdf.drawString(40, y, line)
        y -= 14
    pdf.showPage()
    pdf.save()
    return out.getvalue()
