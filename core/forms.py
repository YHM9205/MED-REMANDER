import io

from django import forms
from django.core.exceptions import ValidationError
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


MAX_AVATAR_BYTES = 15 * 1024 * 1024   # phone photos are big, so we shrink them instead of refusing
MAX_AVATAR_PIXELS = 60_000_000
AVATAR_SIZE = 400


def make_avatar(upload):
    """Turn any picture into a small square-ish JPEG (max 400 px) as bytes."""
    from PIL import Image, ImageOps
    image = Image.open(upload)
    if image.width * image.height > MAX_AVATAR_PIXELS:
        raise ValidationError(_('The picture is too big. Use one under 15 MB.'))
    image = ImageOps.exif_transpose(image).convert('RGBA')   # exif_transpose: phone photos are often rotated
    flat = Image.new('RGB', image.size, 'white')              # transparent parts become white
    flat.paste(image, mask=image.getchannel('A'))
    flat.thumbnail((AVATAR_SIZE, AVATAR_SIZE))
    out = io.BytesIO()
    flat.save(out, 'JPEG', quality=85, optimize=True)
    return out.getvalue()


class AvatarForm(forms.Form):
    avatar = forms.ImageField(
        label=_('Profile picture'),
        widget=forms.FileInput(attrs={'accept': 'image/png,image/jpeg,image/webp,image/gif'}),
    )

    def clean_avatar(self):
        avatar = self.cleaned_data['avatar']
        if avatar.size > MAX_AVATAR_BYTES:
            raise ValidationError(_('The picture is too big. Use one under 15 MB.'))
        return make_avatar(avatar)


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
            'dosage': _('Strength (it is on the box)'),
            'unit': _('Unit'),
            'quantity': _('How many do you have?'),
            'dose_amount': _('How many each time?'),
            'times_per_day': _('How many times a day?'),
            'schedule_mode': _('Who picks the dose times?'),
            'start_date': _('First day'),
            'first_dose_time': _('What time is the first dose?'),
            'notes': _('What is it for?'),
        }
        help_texts = {
            'dosage': _('Example: 500 mg'),
            'quantity': _('Example: 20'),
            'dose_amount': _('Example: 1'),
            'times_per_day': _('Example: 2 means every 12 hours.'),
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
        if times is not None and times > 24:
            self.add_error('times_per_day', _('Use 24 or less.'))
        if quantity is not None and quantity > 5000:
            self.add_error('quantity', _('Use 5000 or less.'))
        start_date = cleaned.get('start_date')
        if start_date and not 2000 <= start_date.year <= 2100:
            self.add_error('start_date', _('Check the year.'))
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
