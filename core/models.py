# type: ignore
import calendar

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Doctor(models.Model):

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='doctors', null=True, blank=True)
    name = models.CharField(max_length=100)
    specialty = models.CharField(max_length=100, blank=True)
    contact_info = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Medicine(models.Model):
    MODES = [('auto', 'Auto'), ('manual', 'Manual')]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='medicines')
    name = models.CharField(max_length=100)
    dosage = models.CharField(max_length=50)
    times_per_day = models.PositiveIntegerField(default=1)
    schedule_mode = models.CharField(max_length=6, choices=MODES, default='auto')
    start_date = models.DateField()
    first_dose_time = models.TimeField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    prescribed_by = models.ForeignKey(
        Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name='medicines'
    )

    UNITS = [('tablet', 'Tablet'), ('capsule', 'Capsule'), ('ml', 'ml'),
             ('drops', 'Drops'), ('spoon', 'Spoon'), ('puff', 'Puff'), ('injection', 'Injection')]
    unit = models.CharField(max_length=10, choices=UNITS, default='tablet')
    quantity = models.DecimalField(max_digits=7, decimal_places=2)
    dose_amount = models.DecimalField(max_digits=6, decimal_places=2, default=1)

    UNIT_LABELS = {
        'tablet': _('tablet(s)'), 'capsule': _('capsule(s)'), 'ml': _('ml'),
        'drops': _('drop(s)'), 'spoon': _('spoon(s)'), 'puff': _('puff(s)'),
        'injection': _('injection(s)'),
    }
    MODE_LABELS = {'auto': _('The app'), 'manual': _('Me')}

    @property
    def unit_label(self):
        return self.UNIT_LABELS.get(self.unit, self.get_unit_display())

    @property
    def mode_label(self):
        return self.MODE_LABELS.get(self.schedule_mode, self.get_schedule_mode_display())

    def __str__(self):
        return self.name

    @property
    def days_left(self):
        doses_left = self.quantity // max(self.dose_amount, 1)
        return int(doses_left // max(self.times_per_day, 1))


class DoseLog(models.Model):
    medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE, related_name='doses')
    scheduled_time = models.DateTimeField()
    taken = models.BooleanField(default=False)
    taken_at = models.DateTimeField(null=True, blank=True)
    reminded = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ['scheduled_time']

    def __str__(self):
        return f'{self.medicine.name} at {self.scheduled_time:%Y-%m-%d %H:%M}'


class Appointment(models.Model):
    KINDS = [
        ('medical', _('Medical')),
        ('general', _('General')),
        ('reminder', _('Reminder')),
    ]

    kind = models.CharField(max_length=10, choices=KINDS, default='medical')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appointments')
    doctor_name = models.CharField(max_length=100)
    doctor = models.ForeignKey(
        Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name='appointments',
    )
    appointment_time = models.DateTimeField()
    location = models.CharField(max_length=100)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reminded = models.BooleanField(default=False, editable=False)

    @property
    def title(self):
        if self.doctor:
            return self.doctor.name
        return self.doctor_name or self.get_kind_display()

    def __str__(self):
        return f'{self.title} - {self.appointment_time:%Y-%m-%d %H:%M}'

    @classmethod
    def for_owner(cls, owner):
        return cls.objects.filter(owner=owner).select_related('doctor')

    @classmethod
    def month_rows(cls, owner, year, month):
        weeks = calendar.Calendar(firstweekday=calendar.SUNDAY).monthdatescalendar(year, month)
        appointments = cls.for_owner(owner).filter(
            appointment_time__year=year,
            appointment_time__month=month,
        ).order_by('appointment_time')
        by_day = {}
        for appointment in appointments:
            day = timezone.localtime(appointment.appointment_time).date()
            by_day.setdefault(day, []).append(appointment)
        return [[(day, by_day.get(day, [])) for day in week] for week in weeks]


def avatar_path(instance, filename):
    return filename


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    birth_date = models.DateField(null=True, blank=True)
    avatar_data = models.BinaryField(blank=True, default=b'', editable=False)
    agreed_at = models.DateTimeField(null=True, blank=True, editable=False)

    @property
    def has_avatar(self):
        return bool(self.avatar_data)

    def __str__(self):
        return f'Profile of {self.user}'

    @property
    def age(self):
        if not self.birth_date:
            return None
        today = timezone.localdate()
        years = today.year - self.birth_date.year
        if (today.month, today.day) < (self.birth_date.month, self.birth_date.day):
            years -= 1
        return years


class PushSubscription(models.Model):
    """One phone or browser that asked for notifications."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='devices')
    endpoint = models.URLField(max_length=1000, unique=True)
    p256dh = models.CharField(max_length=100)
    auth = models.CharField(max_length=50)
    language = models.CharField(max_length=5, default='en')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Device of {self.user}'


class GoogleAccount(models.Model):
    """The Google id that opens this account. The id never changes, the email can."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='google')
    sub = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Google account of {self.user}'
