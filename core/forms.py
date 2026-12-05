from django import forms

from .models import Medicine


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ['name', 'dosage', 'quantity', 'dose_amount', 'times_per_day',
                  'schedule_mode', 'start_date', 'first_dose_time', 'notes']
        labels = {
            'name': 'Medicine name',
            'dosage': 'Dosage (e.g. 500 mg)',
            'quantity': 'Quantity in stock',
            'dose_amount': 'Units per dose',
            'times_per_day': 'Times per day',
            'schedule_mode': 'Schedule mode',
            'start_date': 'Start date',
            'first_dose_time': 'First dose time',
            'notes': 'Notes (what it is for)',
        }
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'first_dose_time': forms.TimeInput(attrs={'type': 'time'}),
        }