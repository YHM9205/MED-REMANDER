import re

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

ARABIC_DIACRITICS_RE = re.compile(r"[ً-ٰٟ]")


def normalize_bot_text(text: str) -> str:
    cleaned = ARABIC_DIACRITICS_RE.sub("", text or "")
    cleaned = re.sub(r"[إأآا]", "ا", cleaned)
    cleaned = cleaned.replace("ى", "ي").replace("ة", "ه").lower()
    cleaned = re.sub(r"\bعلبكم\b", "عليكم", cleaned)
    cleaned = re.sub(r"\bwhats\b", "what is", cleaned)
    return " ".join(cleaned.split())


class Doctor(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='doctors')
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
    MODE_LABELS = {'auto': _('Auto'), 'manual': _('Manual')}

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

    class Meta:
        ordering = ['scheduled_time']

    def __str__(self):
        return f'{self.medicine.name} at {self.scheduled_time:%Y-%m-%d %H:%M}'


class Appointment(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appointments')
    doctor_name = models.CharField(max_length=100)
    doctor = models.ForeignKey(
        Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name='appointments',
    )
    appointment_time = models.DateTimeField()
    location = models.CharField(max_length=100)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        who = self.doctor.name if self.doctor else self.doctor_name
        return f'{who} - {self.appointment_time:%Y-%m-%d %H:%M}'


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    birth_date = models.DateField(null=True, blank=True)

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

    @property
    def age_group(self):
        age = self.age
        if age is None:
            return 'adult'
        if age < 13:
            return 'child'
        if age < 18:
            return 'teen'
        if age < 60:
            return 'adult'
        return 'senior'


class BotAnswer(models.Model):
    AUDIENCE_CHOICES = [
        ('guest', 'Guest'),
        ('user', 'User'),
        ('all', 'All'),
    ]
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        null=True, blank=True, related_name='bot_answers',
    )
    topic = models.CharField(max_length=100)
    keywords = models.CharField(max_length=200, help_text='Comma-separated keywords for the bot answer')
    content = models.TextField()
    audience = models.CharField(max_length=10, choices=AUDIENCE_CHOICES, default='all')
    approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['topic']

    def __str__(self):
        return self.topic

    def matches(self, user, message):
        if self.audience == 'guest' and user.is_authenticated:
            return False
        if self.audience == 'user' and not user.is_authenticated:
            return False
        keywords = [kw.strip().lower() for kw in self.keywords.split(',') if kw.strip()]
        message_lower = message.lower()
        return any(kw in message_lower for kw in keywords)
