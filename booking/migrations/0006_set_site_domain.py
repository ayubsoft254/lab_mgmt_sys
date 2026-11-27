"""
Point the Sites framework record at the public domain.

django.contrib.sites starts as "example.com"; allauth uses it for the site name
and domain in account emails. Values come from settings.SITE_DOMAIN / SITE_NAME.
"""
from django.conf import settings
from django.db import migrations


def set_site_domain(apps, schema_editor):
    Site = apps.get_model('sites', 'Site')
    Site.objects.update_or_create(
        id=getattr(settings, 'SITE_ID', 1),
        defaults={
            'domain': getattr(settings, 'SITE_DOMAIN', 'ictlabs.ttu.ac.ke'),
            'name': getattr(settings, 'SITE_NAME', 'TTU Computer Lab'),
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ('booking', '0005_alter_user_options_and_more'),
        ('sites', '0002_alter_domain_unique'),
    ]

    operations = [
        migrations.RunPython(set_site_domain, migrations.RunPython.noop),
    ]
