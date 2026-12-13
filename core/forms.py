from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import Appointment, Doctor, Medicine, Profile

class SignUpForm(UserCreationForm):
    birth_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    
    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            Profile.objects.create(user=user, birth_date=self.cleaned_data['birth_date'])
        return user


class AppointmentForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        doctor_field = self.fields['doctor']
        if isinstance(doctor_field, forms.ModelChoiceField):
            doctor_field.queryset = Doctor.objects.filter(owner=user)
    class Meta:
        model = Appointment
        fields = ['doctor', 'appointment_time', 'location', 'notes']
        labels = {
            'doctor': 'Doctor',
            'appointment_time': 'Date and time',
            'location': 'Clinic or hospital',
            'notes': 'Notes',
        }
        widgets = {
            'appointment_time': forms.DateTimeInput(
                attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }

class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = ['name', 'specialty', 'contact_info']

class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ['name', 'dosage', 'quantity', 'dose_amount', 'times_per_day',
                  'schedule_mode', 'start_date', 'first_dose_time', 'notes']
        labels = {
            'name': 'Medicine name',
            'dosage': 'Strength of one tablet',
            'quantity': 'Tablets in the box (total)',
            'dose_amount': 'Tablets per dose',
            'times_per_day': 'Doses per day',
            'schedule_mode': 'Schedule mode',
            'start_date': 'Start date',
            'first_dose_time': 'First dose time',
            'notes': 'Notes (what it is for)',
        }
        help_texts = {
            'dosage': 'Example: 500 mg',
            'quantity': 'How many tablets you have now. Example: 20',
            'dose_amount': 'How many tablets you take each time. Usually 1.',
            'times_per_day': 'Example: 2 means every 12 hours.',
            'first_dose_time': 'The time of your first dose each day.',
        }
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'first_dose_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def clean(self):
        cleaned = super().clean()
        quantity = cleaned.get('quantity')
        dose_amount = cleaned.get('dose_amount')
        times = cleaned.get('times_per_day')
        if dose_amount is not None and dose_amount < 1:
            self.add_error('dose_amount', 'Must be at least 1.')
        if times is not None and times < 1:
            self.add_error('times_per_day', 'Must be at least 1.')
        if quantity is not None and dose_amount and quantity < dose_amount:
            self.add_error('quantity', 'The box has fewer tablets than one dose.')
        return cleaned