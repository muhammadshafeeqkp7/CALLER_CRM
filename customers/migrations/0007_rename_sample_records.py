from django.db import migrations


def rename(apps, schema_editor):
    Customer = apps.get_model('customers', 'Customer')
    for c in Customer.objects.filter(source='DEMO'):
        c.name = c.name.replace(' (Demo)', '')
        enquiry = c.enquiries.first()
        c.source = enquiry.pipeline if enquiry else ''
        c.email = c.email or f'sample{c.pk}@example.com'
        c.save()


class Migration(migrations.Migration):
    dependencies = [('customers', '0006_alter_customer_tags')]
    operations = [migrations.RunPython(rename, migrations.RunPython.noop)]
