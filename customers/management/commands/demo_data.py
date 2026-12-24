from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from customers.models import PIPELINES, CallLog, Customer, Enquiry

MARK = '@example.com'  # sample records are identified by this email
NAMES = ['Anu', 'Rahul', 'Fathima', 'Vishnu', 'Sneha', 'Ajmal', 'Meera', 'Nikhil', 'Shahana', 'Arjun',
         'Divya', 'Safwan', 'Akhil', 'Hiba', 'Jithin']
PLACES = ['Nilambur', 'Manjeri', 'Perinthalmanna', 'Wandoor', 'Edakkara']
STATUSES = ['New', 'Open', 'Interested', 'Callback', 'Converted', 'Lost']


class Command(BaseCommand):
    help = 'Add sample data. Use --clear to remove it.'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true')

    def handle(self, *args, **options):
        demo = Customer.objects.filter(email__endswith=MARK)
        CallLog.objects.filter(customer__in=demo).delete()
        demo.delete()
        if options['clear']:
            return self.stdout.write('Sample data removed')
        now = timezone.now()
        for i, name in enumerate(NAMES):
            phone = f'90000000{i + 1:02}'
            if Customer.objects.filter(phone=phone).exists():
                continue
            c = Customer.objects.create(
                name=name, email=f'{name.lower()}{MARK}', phone=phone, location=PLACES[i % 5], source=PIPELINES[i % 4][0],
                status=STATUSES[i % 6], priority=['High', 'Medium', 'Low'][i % 3],
                notes='Asked about course fee', next_followup=now + timedelta(days=i % 5 - 2))
            Enquiry.objects.create(customer=c, pipeline=PIPELINES[i % 4][0], status_then='+2 student',
                                   date=(now - timedelta(days=60 - i)).date())
            for n in range(i % 3 + 1):
                call = CallLog.objects.create(
                    phone=phone, customer=c, direction='in' if (i + n) % 2 == 0 else 'out',
                    agent=['Asha', 'Basil'][(i + n) % 2], status=['Connected', 'Missed', 'Busy'][(i + n) % 3],
                    duration=40 + i * 7 if (i + n) % 3 == 0 else 0)
                CallLog.objects.filter(pk=call.pk).update(created_at=now - timedelta(days=(i + n * 4) % 20))
        self.stdout.write(f'Sample customers: {Customer.objects.filter(email__endswith=MARK).count()}')
