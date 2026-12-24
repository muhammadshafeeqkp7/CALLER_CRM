import re

from django.conf import settings
from django.db import models

PIPELINES = [(p, p) for p in ('Webinar', 'Seminar', 'Meta Ads', 'College Data')]


def clean_phone(value):
    """+91 98765-43210, 098765 43210 -> 9876543210"""
    return re.sub(r'\D', '', value or '')[-10:]


class Customer(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    location = models.CharField(max_length=100, blank=True)
    father_name = models.CharField(max_length=100, blank=True)
    mother_name = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, default='New', db_index=True, choices=[(x, x) for x in (
        'New', 'Open', 'Interested', 'Callback', 'Qualified', 'Proposal Sent', 'Converted', 'Lost', 'Rejected')])
    priority = models.CharField(max_length=6, default='Medium', choices=[(x, x) for x in ('High', 'Medium', 'Low')])
    tags = models.CharField(max_length=200, blank=True, help_text='Separate with commas')
    followup_done_at = models.DateTimeField(null=True, blank=True, editable=False)
    source = models.CharField(max_length=50, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, models.SET_NULL, null=True, blank=True)
    next_followup = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        self.phone = clean_phone(self.phone)

    def save(self, *args, **kwargs):
        self.phone = clean_phone(self.phone)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.name} ({self.phone})'


class Enquiry(models.Model):
    """One person can come through several pipelines."""
    customer = models.ForeignKey(Customer, models.CASCADE, related_name='enquiries')
    pipeline = models.CharField(max_length=20, choices=PIPELINES)
    status_then = models.CharField('Status at that time', max_length=100, blank=True)
    date = models.DateField(null=True, blank=True)


class CallLog(models.Model):
    phone = models.CharField(max_length=15, db_index=True)
    customer = models.ForeignKey(Customer, models.SET_NULL, null=True, blank=True, related_name='calls')
    direction = models.CharField(max_length=3, choices=[('in', 'Incoming'), ('out', 'Outgoing')])
    agent = models.CharField(max_length=50, blank=True)
    note = models.TextField(blank=True)
    status = models.CharField(max_length=20, blank=True)
    duration = models.PositiveIntegerField(default=0)
    recording_url = models.URLField(max_length=500, blank=True)
    sid = models.CharField(max_length=100, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, models.CASCADE)
    phone = models.CharField(max_length=15, blank=True)
