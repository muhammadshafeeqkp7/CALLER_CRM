import csv
import io
from datetime import date, datetime

from django.utils import timezone
from openpyxl import load_workbook

from .models import PIPELINES, CallLog, Customer, Enquiry, clean_phone


def popup_text(phone, before_id=None):
    """Helper."""
    customer = Customer.objects.filter(phone=phone).first()
    calls = CallLog.objects.filter(phone=phone).order_by('-id')
    if before_id:
        calls = calls.filter(id__lt=before_id)
    lines = []
    if customer:
        lines.append(f'{customer.name} - {customer.location or "no location"}')
        for e in customer.enquiries.order_by('-date'):
            when = e.date.strftime('%d %b %Y') if e.date else ''
            lines.append(' | '.join(x for x in (e.pipeline, when, e.status_then) if x))
        if customer.father_name or customer.mother_name:
            lines.append(f'Father: {customer.father_name or "-"} | Mother: {customer.mother_name or "-"}')
    else:
        lines.append(f'NEW CALLER - {phone}')
    incoming = calls.filter(direction='in').count()
    outgoing = calls.filter(direction='out').count()
    lines.append(f'Previous: Incoming {incoming} | Outgoing {outgoing}')
    last = calls.first()
    if last:
        when = timezone.localtime(last.created_at).strftime('%d %b, %I:%M %p')
        lines.append(f'Last: {last.agent or "?"} ({when})')
    noted = calls.exclude(note='').first()
    note = noted.note if noted else (customer.notes if customer else '')
    if note:
        lines.append(f'Note: {note[:150]}')
    return '\n'.join(lines)


def excel_to_csv(file):
    """Helper."""
    book = load_workbook(file, read_only=True, data_only=True)
    out = io.StringIO()
    writer = csv.writer(out)
    for row in book.active.iter_rows(values_only=True):
        writer.writerow([v.strftime('%Y-%m-%d') if isinstance(v, date) else
                         int(v) if isinstance(v, float) and v.is_integer() else v for v in row])
    return out.getvalue()


def parse_date(value):
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y'):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def import_csv(lines):
    """Helper."""
    saved = skipped = 0
    names = {p.lower(): p for p, _ in PIPELINES}
    for raw in csv.DictReader(lines):
        row = {(k or '').strip().lower(): (v or '').strip() for k, v in raw.items() if k}
        phone = clean_phone(row.get('phone'))
        if len(phone) != 10 or not row.get('name'):
            skipped += 1
            continue
        fields = ('name', 'location', 'father_name', 'mother_name', 'email', 'address', 'notes', 'tags')
        data = {f: row[f][:100] if f not in ('address', 'notes', 'email') else row[f]
                for f in fields if row.get(f)}
        customer, _ = Customer.objects.update_or_create(phone=phone, defaults=data)
        CallLog.objects.filter(phone=phone, customer=None).update(customer=customer)
        pipeline = names.get(row.get('pipeline', '').lower())
        if pipeline:
            Enquiry.objects.update_or_create(
                customer=customer, pipeline=pipeline, date=parse_date(row.get('date', '')),
                defaults={'status_then': row.get('status_then', '')[:100]})
        saved += 1
    return saved, skipped


def log_call(phone, direction, **extra):
    """Helper."""
    customer, _ = Customer.objects.get_or_create(phone=phone, defaults={'name': 'NEW CALLER', 'source': 'Phone'})
    return CallLog.objects.create(phone=phone, direction=direction, customer=customer, **extra)
