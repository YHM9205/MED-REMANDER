from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models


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

    def __str__(self):
        return self.name
    
    