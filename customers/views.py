import csv
import io
import logging
from zipfile import BadZipFile

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.crypto import constant_time_compare
from django.views.decorators.http import require_POST
from openpyxl import Workbook

from . import telephony
from .forms import CustomerForm, ProfileForm, RegisterForm
from .models import CallLog, Customer, Profile, clean_phone
from .services import excel_to_csv, import_csv, log_call, popup_text


def is_manager(user):
    return user.is_superuser or user.groups.filter(name='Manager').exists()


def roles(request):
    return {'is_manager': request.user.is_authenticated and is_manager(request.user)}


def call_popup(request):
    """Called by the phone: logs the call and returns popup text."""
    key = request.GET.get('key', '')
    if not constant_time_compare(key.encode(), settings.CALL_API_KEY.encode()):
        return HttpResponse('Wrong key', status=403, content_type='text/plain')
    phone = clean_phone(request.GET.get('phone'))
    direction = request.GET.get('direction', 'in')
    if len(phone) < 7 or direction not in ('in', 'out'):
        return HttpResponse('Bad request', status=400, content_type='text/plain')
    text = popup_text(phone)  # before logging this call
    log_call(phone, direction, agent=request.GET.get('agent', '')[:50])
    return HttpResponse(text, content_type='text/plain; charset=utf-8')


@login_required
def home(request):
    today = timezone.localdate()
    query = request.GET.get('q', '').strip()
    result = None
    if query:
        phone = clean_phone(query)
        result = popup_text(phone) if len(phone) >= 7 else 'Enter the full phone number'
    latest = CallLog.objects.order_by('-id')
    days = latest.filter(created_at__gte=timezone.now() - timezone.timedelta(days=30)).annotate(
        day=TruncDate('created_at')).values('day').annotate(
        incoming=Count('id', filter=Q(direction='in')), outgoing=Count('id', filter=Q(direction='out'))).order_by('day')
    funnel = Customer.objects.values('status').annotate(n=Count('id')).order_by('-n')
    return render(request, 'home.html', {
        'chart': {'days': [d['day'].strftime('%d %b') for d in days], 'in': [d['incoming'] for d in days],
                  'out': [d['outgoing'] for d in days], 'status': [f['status'] for f in funnel],
                  'counts': [f['n'] for f in funnel]},
        'agents': latest.exclude(agent='').order_by().values('agent').annotate(n=Count('id')).order_by('-n')[:10],
        'cards': [
            ('Total Customers', Customer.objects.count()),
            ('Incoming Calls', latest.filter(direction='in').count()),
            ('Outgoing Calls', latest.filter(direction='out').count()),
            ("Today's Calls", latest.filter(created_at__date=today).count()),
            ('Missed', latest.filter(status='Missed').count()),
            ('Follow-ups Today', Customer.objects.filter(next_followup__date=today).count()),
            ('Overdue', Customer.objects.filter(next_followup__lt=timezone.now()).count()),
            ('Converted', Customer.objects.filter(status='Converted').count()),
        ],
        'query': query, 'result': result,
        'calls': latest.select_related('customer')[:20],
    })


@login_required
def live(request):
    """Helper."""
    try:
        after = int(request.GET.get('after', 0))
    except ValueError:
        after = 0
    call = CallLog.objects.filter(id__gt=after, direction='in').order_by('-id').first()
    if not call:
        return JsonResponse({})
    text = popup_text(call.phone, before_id=call.id)
    return JsonResponse({'id': call.id, 'text': text, 'agent': call.agent})


@require_POST
@login_required
def upload(request):
    if not is_manager(request.user):
        raise PermissionDenied
    file = request.FILES.get('file')
    if file:
        try:
            text = excel_to_csv(file) if file.name.lower().endswith('.xlsx') else file.read().decode('utf-8-sig')
            saved, skipped = import_csv(io.StringIO(text, newline=''))
            messages.success(request, f'{saved} saved, {skipped} skipped')
        except (UnicodeDecodeError, BadZipFile, KeyError):
            messages.error(request, 'Could not read the file. Use CSV (UTF-8) or .xlsx')
    return redirect('home')


@login_required
def customers(request):
    g = request.GET
    qs = Customer.objects.select_related('owner').order_by('-id')
    q = g.get('q', '').strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(location__icontains=q)
                       | Q(notes__icontains=q) | Q(tags__icontains=q) | Q(calls__note__icontains=q)).distinct()
    for field in ('status', 'priority'):
        if g.get(field):
            qs = qs.filter(**{field: g[field]})
    now, due = timezone.now(), g.get('due')
    if due == 'completed':
        qs, due = qs.filter(followup_done_at__isnull=False), None
    if due:
        look = {'today': {'next_followup__date': timezone.localdate()}, 'overdue': {'next_followup__lt': now},
                'upcoming': {'next_followup__gt': now},
                'tomorrow': {'next_followup__date': timezone.localdate() + timezone.timedelta(days=1)}}.get(due, {})
        qs = qs.filter(**look).order_by('next_followup')
    params = g.copy()
    params.pop('page', None)
    return render(request, 'customers.html', {
        'page': Paginator(qs, 20).get_page(g.get('page')), 'params': params.urlencode(),
        'statuses': Customer._meta.get_field('status').choices,
        'priorities': Customer._meta.get_field('priority').choices})


@login_required
def customer_edit(request, pk=None):
    customer = get_object_or_404(Customer, pk=pk) if pk else None
    form = CustomerForm(request.POST or None, instance=customer)
    if form.is_valid():
        saved = form.save()
        CallLog.objects.filter(phone=saved.phone, customer=None).update(customer=saved)
        messages.success(request, 'Saved')
        return redirect('customer', saved.pk)
    details = [] if not customer else [
        ('Location', customer.location), ('Father', customer.father_name), ('Mother', customer.mother_name),
        ('Email', customer.email), ('Address', customer.address), ('Source', customer.source),
        ('Tags', customer.tags), ('Owner', customer.owner),
        ('Next follow-up', customer.next_followup and timezone.localtime(customer.next_followup).strftime('%d %b, %I:%M %p'))]
    return render(request, 'customer.html', {
        'form': form, 'customer': customer, 'details': details,
        'calls': customer.calls.order_by('-id')[:50] if customer else [],
        'enquiries': customer.enquiries.all() if customer else []})


@require_POST
@login_required
def customer_delete(request, pk):
    if not is_manager(request.user):
        raise PermissionDenied
    get_object_or_404(Customer, pk=pk).delete()
    return redirect('customers')


@require_POST
@login_required
def click_to_call(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    call = telephony.provider()
    agent = getattr(getattr(request.user, 'profile', None), 'phone', '')
    if not call or not agent:
        messages.error(request, 'Set up a call provider and add your phone number in Profile')
    else:
        try:
            call(agent, customer.phone)
            log_call(customer.phone, 'out', agent=request.user.username)
            messages.success(request, 'Connecting the call')
        except OSError:
            logging.getLogger(__name__).exception('Click to call failed')
            messages.error(request, 'Call failed. Check the provider settings')
    return redirect('customer', pk)


@csrf_exempt
def webhook(request, event):
    """event: incoming, status, end, recording, missed"""
    if not constant_time_compare(request.GET.get('key', '').encode(), settings.CALL_API_KEY.encode()):
        return HttpResponse('Wrong key', status=403)
    data = {**request.GET.dict(), **request.POST.dict()}

    def pick(*names):
        return next((data[n] for n in names if data.get(n)), '')

    outgoing = pick('Direction', 'direction').startswith('out')
    phone = clean_phone(pick('To', 'CallTo', 'phone') if outgoing else pick('From', 'CallFrom', 'phone'))
    sid = pick('CallSid', 'sid')[:100]
    call = CallLog.objects.filter(sid=sid).first() if sid else None
    if not call:
        if len(phone) < 7:
            return HttpResponse('Bad request', status=400)
        call = log_call(phone, 'out' if outgoing else 'in', sid=sid)
    status = 'Missed' if event == 'missed' else pick('DialCallStatus', 'CallStatus', 'Status', 'status')
    if status:
        call.status = {'completed': 'Connected', 'busy': 'Busy', 'no-answer': 'Not Answered',
                       'failed': 'Failed', 'canceled': 'Missed'}.get(status.lower(), status)[:20]
    seconds = pick('DialCallDuration', 'CallDuration', 'Duration', 'duration')
    if seconds.isdecimal():
        call.duration = int(seconds)
    url = pick('RecordingUrl', 'recording_url')
    if url.startswith('https://'):
        call.recording_url = url[:500]
    call.save()
    return HttpResponse('OK')


EXPORT_FIELDS = ['name', 'phone', 'location', 'father_name', 'mother_name', 'email', 'status', 'priority', 'source', 'tags', 'notes']


def excel_response():
    book = Workbook()
    sheet = book.active
    sheet.append(EXPORT_FIELDS)
    for row in Customer.objects.values_list(*EXPORT_FIELDS).iterator():
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if cell.data_type == 'f':
                cell.data_type = 's'
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="customers.xlsx"'
    book.save(response)
    return response


@login_required
def export(request):
    if not is_manager(request.user):
        raise PermissionDenied
    if request.GET.get('format') == 'xlsx':
        return excel_response()
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="customers.csv"'
    fields = EXPORT_FIELDS
    out = csv.writer(response)
    out.writerow(fields)
    for row in Customer.objects.values_list(*fields).iterator():

        out.writerow("'" + v if v and v[0] in '=+-@' else v for v in row)
    return response


@login_required
def profile(request):
    prof, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, initial={'email': request.user.email, 'phone': prof.phone})
    if form.is_valid():
        request.user.email = form.cleaned_data['email']
        request.user.save(update_fields=['email'])
        prof.phone = clean_phone(form.cleaned_data['phone'])
        prof.save()
        messages.success(request, 'Saved')
        return redirect('profile')
    return render(request, 'form.html', {'form': form, 'title': 'Profile', 'is_profile': True})


@require_POST
@login_required
def followup_done(request, pk):
    Customer.objects.filter(pk=pk).update(next_followup=None, followup_done_at=timezone.now())
    messages.success(request, 'Follow-up completed')
    return redirect('customer', pk)


@login_required
def reports(request):
    if not is_manager(request.user):
        raise PermissionDenied
    period, agent = request.GET.get('period', 'day'), request.GET.get('agent', '')
    today = timezone.localdate()
    start = {'week': today - timezone.timedelta(days=today.weekday()), 'month': today.replace(day=1),
             'year': today.replace(month=1, day=1)}.get(period, today)
    calls = CallLog.objects.filter(created_at__date__gte=start)
    agents = CallLog.objects.exclude(agent='').order_by().values_list('agent', flat=True).distinct()
    if agent:
        calls = calls.filter(agent=agent)
    new = Customer.objects.filter(created_at__date__gte=start)
    return render(request, 'reports.html', {
        'period': period, 'agent': agent, 'agents': agents, 'start': start,
        'periods': [('day', 'Daily'), ('week', 'Weekly'), ('month', 'Monthly'), ('year', 'Yearly')],
        'totals': [('Calls', calls.count()), ('Incoming', calls.filter(direction='in').count()),
                   ('Outgoing', calls.filter(direction='out').count()),
                   ('Missed', calls.filter(status='Missed').count()), ('New customers', new.count()),
                   ('Follow-ups completed', Customer.objects.filter(followup_done_at__date__gte=start).count()),
                   ('Overdue now', Customer.objects.filter(next_followup__lt=timezone.now()).count())],
        'by_agent': calls.values('agent').annotate(
            total=Count('id'), incoming=Count('id', filter=Q(direction='in')),
            missed=Count('id', filter=Q(status='Missed'))).order_by('-total'),
        'leads': Customer.objects.values('status').annotate(n=Count('id')).order_by('-n')})


@require_POST
@login_required
def test_call(request):
    if not is_manager(request.user):
        raise PermissionDenied
    phone = clean_phone(request.POST.get('phone'))
    if len(phone) != 10:
        return HttpResponse('Bad request', status=400)
    log_call(phone, 'in', agent=request.user.username)
    return HttpResponse('OK')


@login_required
def users(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    add = RegisterForm(request.POST if request.POST.get('action') == 'add' else None)
    if add.is_valid():
        add.save()
        messages.success(request, 'User created')
        return redirect('users')
    if request.method == 'POST' and not add.is_bound:
        user = get_object_or_404(User, pk=request.POST.get('id'), is_superuser=False)
        action = request.POST.get('action')
        group, _ = Group.objects.get_or_create(name='Manager')
        if action in ('approve', 'disable'):
            user.is_active = action == 'approve'
            user.save(update_fields=['is_active'])
        elif action == 'manager':
            user.groups.add(group)
        elif action == 'agent':
            user.groups.remove(group)
        messages.success(request, f'{user.username} updated')
        return redirect('users')
    return render(request, 'users.html', {
        'form': add,
        'users': User.objects.order_by('is_active', 'username').prefetch_related('groups')})
