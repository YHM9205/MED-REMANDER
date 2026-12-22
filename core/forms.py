from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Appointment, Doctor, DoseLog, Medicine, Profile


class SignUpForm(UserCreationForm):
    email = forms.EmailField(label=_('Email'), required=True)
    birth_date = forms.DateField(
        label=_('Birth date'),
        widget=forms.DateInput(attrs={'type': 'date'})
    )

    class Meta(UserCreationForm.Meta):
        fields = ('username', 'email')

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            Profile.objects.create(user=user, birth_date=self.cleaned_data['birth_date'])
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['birth_date']
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }


MAX_AVATAR_BYTES = 2 * 1024 * 1024


class AvatarForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['avatar']
        labels = {'avatar': _('Profile picture')}
        widgets = {
            'avatar': forms.FileInput(attrs={'accept': 'image/png,image/jpeg,image/webp,image/gif'}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if isinstance(avatar, UploadedFile) and avatar.size > MAX_AVATAR_BYTES:
            raise ValidationError(_('The picture is too big. Use one under 2 MB.'))
        return avatar


class AccountForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email']
        labels = {'username': _('Username'), 'email': _('Email')}


class AppointmentForm(forms.ModelForm):
    KIND_FIELDS = {
        'medical': ('doctor', 'appointment_time', 'location', 'notes'),
        'general': ('doctor_name', 'appointment_time', 'location', 'notes'),
        'reminder': ('doctor_name', 'appointment_time', 'notes'),
    }

    def __init__(self, *args, user=None, kind='medical', **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.kind = kind
        for name in list(self.fields):
            if name not in self.KIND_FIELDS[kind]:
                del self.fields[name]
        if kind == 'medical':
            doctor_field = self.fields['doctor']
            if isinstance(doctor_field, forms.ModelChoiceField):
                doctor_field.queryset = Doctor.objects.filter(Q(owner=user) | Q(owner__isnull=True))
        if kind == 'general':
            self.fields['location'].required = False
            self.fields['location'].label = _('Place')

    class Meta:
        model = Appointment
        fields = ['doctor', 'doctor_name', 'appointment_time', 'location', 'notes']
        labels = {
            'doctor': _('Doctor'),
            'doctor_name': _('Title'),
            'appointment_time': _('Date and time'),
            'location': _('Clinic or hospital'),
            'notes': _('Notes'),
        }
        widgets = {
            'appointment_time': forms.DateTimeInput(
                attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }


class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = ['name', 'specialty', 'contact_info']
        labels = {
            'name': _('Name'),
            'specialty': _('Specialty'),
            'contact_info': _('Contact info'),
        }


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ['name', 'dosage', 'unit', 'quantity', 'dose_amount', 'times_per_day',
                  'schedule_mode', 'start_date', 'first_dose_time', 'notes']
        labels = {
            'name': _('Medicine name'),
            'dosage': _('Strength'),
            'unit': _('Unit'),
            'quantity': _('Amount in the box (total)'),
            'dose_amount': _('Amount per dose'),
            'times_per_day': _('Doses per day'),
            'schedule_mode': _('Schedule mode'),
            'start_date': _('Start date'),
            'first_dose_time': _('First dose time'),
            'notes': _('Notes (what it is for)'),
        }
        help_texts = {
            'dosage': _('Example: 500 mg'),
            'quantity': _('How much you have now. Example: 20'),
            'dose_amount': _('How much you take each time. Usually 1.'),
            'times_per_day': _('Example: 2 means every 12 hours.'),
            'first_dose_time': _('The time of your first dose each day.'),
        }
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'first_dose_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['unit'].choices = [(code, Medicine.UNIT_LABELS[code]) for code, _label in Medicine.UNITS]
        self.fields['schedule_mode'].choices = [(code, Medicine.MODE_LABELS[code]) for code, _label in Medicine.MODES]

    def clean(self):
        cleaned = super().clean()
        quantity = cleaned.get('quantity')
        dose_amount = cleaned.get('dose_amount')
        times = cleaned.get('times_per_day')
        if dose_amount is not None and dose_amount < 1:
            self.add_error('dose_amount', _('Must be at least 1.'))
        if times is not None and times < 1:
            self.add_error('times_per_day', _('Must be at least 1.'))
        if quantity is not None and dose_amount and quantity < dose_amount:
            self.add_error('quantity', _('The box has less than one dose.'))
        return cleaned


class DoseForm(forms.ModelForm):
    class Meta:
        model = DoseLog
        fields = ['scheduled_time']
        labels = {'scheduled_time': _('Dose date and time')}
        widgets = {
            'scheduled_time': forms.DateTimeInput(
                attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }
