"""Copy everything from the old database to the new one, once.

Runs after `migrate` when both DATABASE_URL and NEON_DATABASE_URL are set.
The old database is only read. If a row fails, nothing is saved and the build stops.
"""
from django.apps import apps
from django.conf import settings
from django.core.management.color import no_style
from django.db import connections, transaction

MODELS = [
    'auth.User', 'core.Profile', 'core.Doctor', 'core.Medicine', 'core.DoseLog', 'core.Appointment',
    'core.PushSubscription', 'core.GoogleAccount', 'sessions.Session',
]


def copy_old_database(using='default', old='old', **kwargs):
    if using != 'default' or old not in settings.DATABASES:
        return
    models = [apps.get_model(name) for name in MODELS]
    if models[0].objects.using(using).exists():
        return  # already copied
    with transaction.atomic(using=using):
        for model in models:
            rows = list(model.objects.using(old).order_by('pk'))
            for row in rows:
                row.save_base(raw=True, force_insert=True, using=using)  # raw keeps ids and dates as they were
            found = model.objects.using(using).count()
            if found != len(rows):
                raise RuntimeError(f'{model.__name__}: copied {found} of {len(rows)}')
            print(f'Copied {found} {model.__name__}')
        with connections[using].cursor() as cursor:
            for sql in connections[using].ops.sequence_reset_sql(no_style(), models):
                cursor.execute(sql)
