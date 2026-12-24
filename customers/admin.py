from django.contrib import admin
from .models import CallLog, Customer, Enquiry


class EnquiryInline(admin.TabularInline):
    model = Enquiry
    extra = 1


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'location', 'created_at')
    search_fields = ('name', 'phone', 'location')
    inlines = [EnquiryInline]


@admin.register(CallLog)
class CallLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'phone', 'customer', 'direction', 'agent', 'note')
    list_filter = ('direction', 'agent')
    search_fields = ('phone', 'customer__name')

from .models import Profile

admin.site.register(Profile)
