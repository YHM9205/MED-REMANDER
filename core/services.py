import math
from datetime import datetime, timedelta

from django.utils import timezone

from .models import DoseLog


def build_schedule(medicine):
    """Auto mode: one DoseLog per dose, from now until the stock runs out."""
    if medicine.schedule_mode != 'auto':
        return
    now = timezone.now()
    medicine.doses.filter(taken=False, scheduled_time__gte=now).delete()
    gap = timedelta(hours=24 / max(medicine.times_per_day, 1))
    first = timezone.make_aware(datetime.combine(medicine.start_date, medicine.first_dose_time))
    if first < now:
        first += gap * math.ceil((now - first) / gap)
    dose = medicine.dose_amount or 1
    total = int(medicine.quantity // dose)
    DoseLog.objects.bulk_create(
        DoseLog(medicine=medicine, scheduled_time=first + gap * i) for i in range(total)
    )