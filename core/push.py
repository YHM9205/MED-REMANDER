"""Phone notifications (Web Push).

The browser gives us a private address for the device, we save it, and send short
encrypted messages to it. A message never names the medicine, because it can show
on a locked screen.
"""
import base64
import json
import logging
import os
from datetime import timedelta
from functools import lru_cache
from urllib.parse import urlparse

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import override

from .models import Appointment, DoseLog, PushSubscription

logger = logging.getLogger(__name__)

# Only the real push services. Without this list, a user could make our server call any address.
PUSH_HOSTS = ('fcm.googleapis.com', 'updates.push.services.mozilla.com')
PUSH_HOST_ENDINGS = ('.push.apple.com', '.notify.windows.com', '.push.services.mozilla.com')

# The timer calls us every 10 minutes, so look 10 minutes ahead; the look back covers a slow wake up
LOOK_AHEAD = timedelta(minutes=10)
LOOK_BACK = timedelta(minutes=30)
BEFORE_VISIT = timedelta(hours=1)

P256_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def is_push_address(url):
    try:
        parts = urlparse(url)
        port = parts.port
    except (TypeError, ValueError):
        return False
    host = parts.hostname or ''
    return (parts.scheme == 'https' and port in (None, 443) and not parts.username
            and (host in PUSH_HOSTS or host.endswith(PUSH_HOST_ENDINGS)))


@lru_cache(maxsize=1)
def private_key():
    """The key that proves a message came from this site. Made from SECRET_KEY, so it is never stored."""
    seed = HKDF(algorithm=hashes.SHA256(), length=48, salt=None, info=b'med-reminder web push').derive(
        settings.SECRET_KEY.encode())
    return ec.derive_private_key(int.from_bytes(seed, 'big') % (P256_ORDER - 1) + 1, ec.SECP256R1())


def public_key():
    raw = private_key().public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()


def send(subscription, body, page='home'):
    """Send one message. True when the push service accepted it."""
    from py_vapid import Vapid02
    from pywebpush import WebPushException, webpush

    site = os.environ.get('RENDER_EXTERNAL_URL', 'https://medreminder-ljem.onrender.com')
    try:
        webpush(
            subscription_info={
                'endpoint': subscription.endpoint,
                'keys': {'p256dh': subscription.p256dh, 'auth': subscription.auth},
            },
            data=json.dumps({'title': 'MED-Reminder', 'body': body, 'url': reverse(page)}),
            vapid_private_key=Vapid02(private_key=private_key()),
            vapid_claims={'sub': site},
            headers={'Urgency': 'high'},
            ttl=3600,
            timeout=10,
        )
        return True
    except WebPushException as error:
        status = getattr(error.response, 'status_code', None)
        if status in (404, 410):
            subscription.delete()  # the device turned notifications off
        else:
            logger.warning('Push was refused with status %s', status)
    except Exception as error:
        logger.warning('Push failed: %s', type(error).__name__)
    return False


def claim(queryset):
    """Mark rows as reminded and return only the ones we got, so two timers never remind twice."""
    return [row for row in queryset
            if type(row).objects.filter(pk=row.pk, reminded=False).update(reminded=True)]


def clock(moments):
    return ', '.join(sorted({timezone.localtime(moment).strftime('%H:%M') for moment in moments}))


def send_due(now=None):
    now = now or timezone.now()
    devices = {}
    for subscription in PushSubscription.objects.filter(user__is_active=True):
        devices.setdefault(subscription.user_id, []).append(subscription)
    if not devices:
        return 0

    doses = {}
    for dose in claim(DoseLog.objects.filter(
            medicine__owner__in=devices, taken=False, reminded=False,
            scheduled_time__gt=now - LOOK_BACK, scheduled_time__lte=now + LOOK_AHEAD,
    ).select_related('medicine')):
        doses.setdefault(dose.medicine.owner_id, []).append(dose.scheduled_time)

    mine = Appointment.objects.filter(owner__in=devices, reminded=False)
    visits, notes = {}, {}
    for visit in claim(mine.exclude(kind='reminder').filter(
            appointment_time__gt=now, appointment_time__lte=now + BEFORE_VISIT + LOOK_AHEAD)):
        visits.setdefault(visit.owner_id, []).append(visit.appointment_time)
    for note in claim(mine.filter(
            kind='reminder', appointment_time__gt=now - LOOK_BACK, appointment_time__lte=now + LOOK_AHEAD)):
        notes.setdefault(note.owner_id, []).append(note.appointment_time)

    sent = 0
    for user_id, subscriptions in devices.items():
        for subscription in subscriptions:
            with override(subscription.language):
                messages = []
                if user_id in doses:
                    messages.append((_('Time for your medicine: %s') % clock(doses[user_id]), 'medicine-list'))
                if user_id in visits:
                    messages.append((_('You have an appointment at %s') % clock(visits[user_id]), 'calendar'))
                if user_id in notes:
                    messages.append((_('You have a reminder at %s') % clock(notes[user_id]), 'calendar'))
                for body, page in messages:
                    if subscription.pk and send(subscription, body, page):
                        sent += 1
    return sent
