from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .models import CallLog, Customer


class CallerTests(TestCase):
    def call(self, phone, **extra):
        return self.client.get('/api/call/', {'key': settings.CALL_API_KEY, 'phone': phone, **extra})

    def test_flow(self):
        self.assertContains(self.call('9876543210'), 'NEW CALLER')
        self.client.force_login(User.objects.create_superuser('a', 'a@a.com', 'x'))
        csv = b'name,phone,location,pipeline,date,status_then\nAnu,+91 98765 43210,Nilambur,webinar,10-10-2026,+2 student\n,123,,,,\n'
        self.client.post('/upload/', {'file': SimpleUploadedFile('a.csv', csv)})
        self.assertEqual(Customer.objects.get().phone, '9876543210')
        r = self.call('+919876543210', agent='Rahul')
        for text in ('Anu - Nilambur', 'Webinar | 10 Oct 2026 | +2 student', 'Incoming 1 | Outgoing 0'):
            self.assertContains(r, text)
        self.assertEqual(CallLog.objects.count(), 2)
        self.assertContains(self.client.get('/'), 'Anu')
        self.assertIn('Anu', self.client.get('/live/').json()['text'])

    def test_wrong_key(self):
        self.assertEqual(self.client.get('/api/call/', {'key': 'x', 'phone': '9876543210'}).status_code, 403)


class CrmTests(TestCase):
    def test_webhook_and_pages(self):
        url = f'/api/webhook/status/?key={settings.CALL_API_KEY}'
        data = {'From': '+919000000002', 'CallSid': 'a1', 'CallStatus': 'no-answer'}
        self.client.post(url, data)
        self.client.post(url, {**data, 'CallDuration': '5'})
        call = CallLog.objects.get()
        self.assertEqual((call.status, call.duration), ('Not Answered', 5))
        self.client.force_login(User.objects.create_superuser('b', 'b@b.com', 'x'))
        pk = call.customer.pk
        for page in ('/', '/customers/?q=900&due=overdue', '/customers/new/', f'/customers/{pk}/',
                     '/customers/export/', '/profile/', '/accounts/password_change/'):
            self.assertEqual(self.client.get(page).status_code, 200, page)
        self.client.post(f'/customers/{pk}/call/')
        self.client.logout()
        for page in ('/accounts/login/', '/accounts/password_reset/'):
            self.assertEqual(self.client.get(page).status_code, 200, page)


class ReportExcelTests(TestCase):
    def test_excel_followup_reports(self):
        import io
        from openpyxl import Workbook, load_workbook
        self.client.force_login(User.objects.create_superuser('c', 'c@c.com', 'x'))
        book = Workbook()
        book.active.append(['name', 'phone', 'tags'])
        book.active.append(['Ravi', 9000000077.0, 'hot'])
        data = io.BytesIO()
        book.save(data)
        self.client.post('/upload/', {'file': SimpleUploadedFile('a.xlsx', data.getvalue())})
        self.client.post('/upload/', {'file': SimpleUploadedFile('bad.xlsx', b'junk')})
        c = Customer.objects.get(phone='9000000077')
        self.client.post(f'/customers/{c.pk}/done/')
        self.assertContains(self.client.get('/customers/?due=completed&q=hot'), '9000000077')
        for period in ('day', 'week', 'month', 'year'):
            self.assertContains(self.client.get(f'/reports/?period={period}'), 'Agent report')
        Customer.objects.filter(pk=c.pk).update(name='=1+1')
        out = load_workbook(io.BytesIO(self.client.get('/customers/export/?format=xlsx').content))
        self.assertTrue(all(cell.data_type != 'f' for row in out.active for cell in row))


class PageTests(TestCase):
    def test_pages_and_test_call(self):
        self.client.force_login(User.objects.create_superuser('d', 'd@d.com', 'x'))
        self.assertEqual(self.client.post('/test-call/', {'phone': '9000000088'}).status_code, 200)
        self.assertIn('NEW CALLER', self.client.get('/live/').json()['text'])
        for page in ('/', '/customers/', '/reports/', '/profile/', '/customers/new/', '/accounts/password_change/'):
            self.assertContains(self.client.get(page), 'Dashboard</a>')


class UserTests(TestCase):
    def test_admin_creates_and_disables_user(self):
        pw = 'Kerala#Crm2026'
        self.assertEqual(self.client.get('/register/').status_code, 404)
        self.client.force_login(User.objects.create_superuser('boss', 'b@b.com', 'x'))
        self.client.post('/users/', {'action': 'add', 'username': 'ravi', 'password1': pw, 'password2': pw})
        ravi = User.objects.get(username='ravi')
        login = {'username': 'ravi', 'password': pw}
        self.client.logout()
        self.assertEqual(self.client.post('/accounts/login/', login).status_code, 302)
        self.assertEqual(self.client.get('/users/').status_code, 403)
        ravi.is_active = False
        ravi.save()
        self.client.logout()
        self.assertContains(self.client.post('/accounts/login/', login), 'Contact your admin')
