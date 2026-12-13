from django.conf import settings
from django.db import models
from django.utils import timezone
  
class Medicine(models.Model):
    MODES = [('auto', 'Auto'), ('manual', 'Manual')]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='medicines')
    name = models.CharField(max_length=100)
    dosage = models.CharField(max_length=50)
    quantity = models.PositiveIntegerField()
    dose_amount = models.PositiveIntegerField(default=1)
    times_per_day = models.PositiveIntegerField(default=1)
    schedule_mode = models.CharField(max_length=6, choices=MODES, default='auto')
    start_date = models.DateField()
    first_dose_time = models.TimeField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    prescribed_by = models.ForeignKey('Doctor', on_delete=models.SET_NULL, null=True, blank=True, related_name='medicines')
       
    def __str__(self):
        return self.name

    @property
    def days_left(self):
        return self.quantity // max(self.dose_amount * self.times_per_day, 1)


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
    keywords = models.CharField(max_length=200, help_text="Comma-separated keywords for the bot answer")
    audience = models.CharField(max_length=10, choices=AUDIENCE_CHOICES, default='guest')
    content = models.TextField()
    audience = models.CharField(max_length=10, choices=AUDIENCE_CHOICES, default='all')
    approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['topic']
        
    def __str__(self):
        return self.content
    def matches (self, user, message):
        if self.audience == 'guest' and user.is_authenticated:
            return False
        if self.audience == 'user' and not user.is_authenticated:
            return False
        keywords = [kw.strip().lower() for kw in self.keywords.split(',') if kw.strip()]
        message_lower = message.lower()
        return any(kw in message_lower for kw in keywords)

class DoseLog(models.Model):
    medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE, related_name='doses')
    scheduled_time = models.DateTimeField()
    taken = models.BooleanField(default=False)
    taken_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['scheduled_time']

    def __str__(self):
        return f'{self.medicine} at {self.scheduled_time:%Y-%m-%d %H:%M}'
    
class Doctor(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='doctors')
    name = models.CharField(max_length=100)
    specialty = models.CharField(max_length=100, blank=True)
    contact_info = models.TextField(blank=True)

    def __str__(self):
        return self.name  
    

class Appointment(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appointments')
    doctor_name = models.CharField(max_length=100)
    appointment_time = models.DateTimeField()
    location = models.CharField(max_length=100)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    doctor = models.ForeignKey('Doctor', on_delete=models.SET_NULL, null=True, blank=True, related_name='appointments')
    
    
    def __str__(self):
        return f'{self.doctor} at {self.appointment_time:%Y-%m-%d %H:%M}'
    
class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    birth_date = models.DateField(null=True, blank=True)

    @property
    def age(self):
        if self.birth_date is None:
            return None
        today = timezone.now().date()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )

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

    def __str__(self):
        return f'Profile of {self.user.username}'