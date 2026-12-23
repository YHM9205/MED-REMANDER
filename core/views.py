import calendar
import hashlib
from datetime import date

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import PasswordChangeView
from django.db.models import Q
from django.http import Http404, HttpResponse, HttpResponseNotModified, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import (
    AccountForm,
    AvatarForm,
    AppointmentForm,
    DoctorForm,
    DoseForm,
    MedicineForm,
    ProfileForm,
    SignUpForm,
)
from .models import (
    Appointment,
    Doctor,
    DoseLog,
    Medicine,
    Profile,
)
from .chatbot import ask_gemini, clean_reply, is_rate_limited, split_links
from .services import build_schedule

TIPS = [
    gettext_lazy('Drink water with your medicine unless your doctor says otherwise.'),
    gettext_lazy('Keep your medicines in a cool, dry place, away from direct sun.'),
    gettext_lazy('Rest is part of getting better. Try to sleep early tonight.'),
    gettext_lazy('Take your medicine at the same time every day, it becomes a habit.'),
    gettext_lazy('Never stop an antibiotic early, even if you feel better.'),
    gettext_lazy('A short walk can lift your mood and your energy.'),
    gettext_lazy('Write down any question for your doctor before the appointment.'),
    gettext_lazy('Missed a dose? It happens to everyone. If you are unsure what to do next, ask your pharmacist.'),
    gettext_lazy('Taking your medicine today is already a good day of looking after yourself.'),
    gettext_lazy('Feeling tired of taking medicine every day is common. Telling someone you trust can make it lighter.'),
    gettext_lazy('Getting better is rarely a straight line. A slow day does not undo your progress.'),
]


def home(request):
    context: dict[str, object] = {'tip': TIPS[timezone.localdate().toordinal() % len(TIPS)]}
    if request.user.is_authenticated:
        context['next_appointment'] = Appointment.objects.filter(
            owner=request.user, appointment_time__gte=timezone.now()
        ).order_by('appointment_time').first()
        context['doses_left'] = DoseLog.objects.filter(
            medicine__owner=request.user,
            scheduled_time__date=timezone.localdate(),
            taken=False,
        ).count()
    return render(request, 'home.html', context)


def game(request):
    return render(request, 'game.html')


class SignUp(CreateView):
    form_class = SignUpForm
    template_name = 'registration/signup.html'
    success_url = reverse_lazy('login')

#make the calender view as a system for the appointments and the user can see the appointments in a calender view and can add, edit and delete appointments

@login_required
def calendar_view(request, year=None, month=None):
    today = timezone.localdate()
    year = today.year if year is None else year
    month = today.month if month is None else month
    if not 1900 <= year <= 2100 or not 1 <= month <= 12:
        raise Http404('Calendar month does not exist.')

    rows = Appointment.month_rows(request.user, year, month)
    previous_month = (year, month - 1) if month > 1 else (year - 1, 12)
    next_month = (year, month + 1) if month < 12 else (year + 1, 1)

    my_appointments = Appointment.for_owner(request.user)
    return render(request, 'calendar.html', {
        'today_appointments': my_appointments.filter(appointment_time__date=today).order_by('appointment_time'),
        'upcoming': my_appointments.filter(appointment_time__gte=timezone.now()).order_by('appointment_time')[:10],
        'rows': rows,
        'year': year,
        'month': month,
        'month_name': calendar.month_name[month],
        'month_date': date(year, month, 1),
        'weekdays': [_('Sun'), _('Mon'), _('Tue'), _('Wed'), _('Thu'), _('Fri'), _('Sat')],
        'today': today,
        'prev': previous_month,
        'next': next_month,
    })


class ProfileUpdate(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = 'profile_form.html'
    success_url = reverse_lazy('settings')

    def get_object(self, queryset=None):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return profile

@login_required
def settings_page(request):
    return render(request, 'settings.html')


class AccountUpdate(LoginRequiredMixin, UpdateView):
    form_class = AccountForm
    template_name = 'account_form.html'
    success_url = reverse_lazy('user-card')

    def get_object(self, queryset=None):
        return self.request.user


class PasswordChange(PasswordChangeView):
    template_name = 'password_change.html'
    success_url = reverse_lazy('user-card')


@login_required
def export_data(request):
    user = request.user
    profile = Profile.objects.filter(user=user).first()
    data = {
        'user': {
            'username': user.username,
            'email': user.email,
            'joined': user.date_joined,
            'birth_date': profile.birth_date if profile else None,
        },
        'doctors': list(user.doctors.values('name', 'specialty', 'contact_info')),
        'medicines': [
            {
                'name': m.name,
                'dosage': m.dosage,
                'unit': m.unit,
                'quantity': m.quantity,
                'dose_amount': m.dose_amount,
                'times_per_day': m.times_per_day,
                'start_date': m.start_date,
                'first_dose_time': m.first_dose_time,
                'notes': m.notes,
                'doses': list(m.doses.values('scheduled_time', 'taken', 'taken_at')),
            }
            for m in user.medicines.all()
        ],
        'appointments': [
            {
                'kind': a.kind,
                'doctor': a.title,
                'appointment_time': a.appointment_time,
                'location': a.location,
                'notes': a.notes,
            }
            for a in user.appointments.select_related('doctor')
        ],
    }
    response = JsonResponse(data, json_dumps_params={'indent': 2, 'ensure_ascii': False})
    response['Content-Disposition'] = 'attachment; filename="my-medreminder-data.json"'
    return response


@login_required
def delete_account(request):
    error = None
    if request.method == 'POST':
        confirmed = request.POST.get('confirm', '').strip() == 'DELETE'
        if confirmed and request.user.check_password(request.POST.get('password', '')):
            user = request.user
            logout(request)
            user.delete()
            return redirect('home')
        error = _('Wrong password or confirmation word.')
    return render(request, 'delete_account.html', {'error': error})


class OwnedMedicineMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Medicine.objects.filter(owner=self.request.user)


class SearchMixin:
    search_fields = ('name',)

    def get_search_text(self):
        return self.request.GET.get('q', '').strip()[:100]

    def filter_by_search(self, queryset):
        text = self.get_search_text()
        if text:
            match = Q()
            for field in self.search_fields:
                match |= Q(**{f'{field}__icontains': text})
            queryset = queryset.filter(match)
        return queryset

    def get_queryset(self):
        return self.filter_by_search(super().get_queryset())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['q'] = self.get_search_text()
        return context


class MedicineList(SearchMixin, OwnedMedicineMixin, ListView):
    template_name = 'medicine_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['today_doses'] = DoseLog.objects.filter(
            medicine__owner=self.request.user,
            scheduled_time__date=timezone.localdate(),
        ).select_related('medicine')
        return context


class MedicineDetail(OwnedMedicineMixin, DetailView):
    template_name = 'medicine_detail.html'


class MedicineCreate(LoginRequiredMixin, CreateView):
    form_class = MedicineForm
    template_name = 'medicine_form.html'
    success_url = reverse_lazy('medicine-list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        build_schedule(self.object)
        return response


class MedicineUpdate(OwnedMedicineMixin, UpdateView):
    form_class = MedicineForm
    template_name = 'medicine_form.html'
    success_url = reverse_lazy('medicine-list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        build_schedule(self.object)
        return response


@login_required
def dose_add(request, pk):
    medicine = get_object_or_404(Medicine, pk=pk, owner=request.user)
    if medicine.schedule_mode != 'manual':
        return redirect('medicine-detail', pk=pk)
    form = DoseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        dose = form.save(commit=False)
        dose.medicine = medicine
        dose.save()
        return redirect('medicine-detail', pk=pk)
    return render(request, 'dose_form.html', {'form': form, 'medicine': medicine})


class MedicineDelete(OwnedMedicineMixin, DeleteView):
    template_name = 'medicine_confirm_delete.html'
    success_url = reverse_lazy('medicine-list')


class OwnedDoctorMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Doctor.objects.filter(owner=self.request.user).order_by('name')


class DoctorList(SearchMixin, LoginRequiredMixin, ListView):
    template_name = 'doctor_list.html'
    search_fields = ('name', 'specialty')

    def get_queryset(self):

        return self.filter_by_search(Doctor.objects.filter(
            Q(owner=self.request.user) | Q(owner__isnull=True)
        ).order_by('name'))


class DoctorCreate(LoginRequiredMixin, CreateView):
    form_class = DoctorForm
    template_name = 'doctor_form.html'
    success_url = reverse_lazy('doctor-list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class DoctorUpdate(OwnedDoctorMixin, UpdateView):
    form_class = DoctorForm
    template_name = 'doctor_form.html'
    success_url = reverse_lazy('doctor-list')


class DoctorDelete(OwnedDoctorMixin, DeleteView):
    template_name = 'doctor_confirm_delete.html'
    success_url = reverse_lazy('doctor-list')


class OwnedAppointmentMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Appointment.objects.filter(owner=self.request.user).order_by('appointment_time')


class AppointmentCreate(LoginRequiredMixin, CreateView):
    form_class = AppointmentForm
    template_name = 'appointment_form.html'
    success_url = reverse_lazy('calendar')

    def get_kind(self):
        kind = self.request.GET.get('kind')
        return kind if kind in dict(Appointment.KINDS) else None

    def get(self, request, *args, **kwargs):
        if self.get_kind() is None:
            return render(request, 'appointment_kind.html')
        return super().get(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        kwargs['kind'] = self.get_kind() or 'medical'
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['kind_label'] = dict(Appointment.KINDS)[self.get_kind() or 'medical']
        return context

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class AppointmentUpdate(OwnedAppointmentMixin, UpdateView):
    form_class = AppointmentForm
    template_name = 'appointment_form.html'
    success_url = reverse_lazy('calendar')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        kwargs['kind'] = self.object.kind
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['kind_label'] = self.object.get_kind_display()
        return context


class AppointmentDelete(OwnedAppointmentMixin, DeleteView):
    template_name = 'appointment_confirm_delete.html'
    success_url = reverse_lazy('calendar')


class DoseHistory(SearchMixin, LoginRequiredMixin, ListView):
    template_name = 'history.html'
    search_fields = ('medicine__name',)
    context_object_name = 'doses'

    def get_queryset(self):
        return self.filter_by_search(DoseLog.objects.filter(
            Q(scheduled_time__lt=timezone.now()) | Q(taken=True),
            medicine__owner=self.request.user,
        ).select_related('medicine').order_by('-scheduled_time'))


@login_required
@require_POST
def take_dose(request, pk):
    dose = get_object_or_404(DoseLog, pk=pk, medicine__owner=request.user)

    updated = DoseLog.objects.filter(pk=dose.pk, taken=False).update(
        taken=True, taken_at=timezone.now())
    if updated:
        medicine = dose.medicine
        medicine.quantity = max(medicine.quantity - medicine.dose_amount, 0)
        medicine.save(update_fields=['quantity'])
    return redirect('medicine-list')


@login_required
def user_card(request):
    profile, _created = Profile.objects.get_or_create(user=request.user)
    if request.method == 'POST' and 'remove' in request.POST:
        profile.avatar_data = b''
        profile.save(update_fields=['avatar_data'])
        return redirect('user-card')
    form = AvatarForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        profile.avatar_data = form.cleaned_data['avatar']
        profile.save(update_fields=['avatar_data'])
        return redirect('user-card')
    return render(request, 'user_card.html', {'form': form, 'account_form': AccountForm(instance=request.user)})


@login_required
def avatar_image(request):
    """Your own picture. Nobody else gets one, so there is nothing to look up by number."""
    data = bytes(Profile.objects.filter(user=request.user).values_list('avatar_data', flat=True).first() or b'')
    if not data:
        raise Http404
    etag = '"' + hashlib.md5(data).hexdigest() + '"'
    headers = {'ETag': etag, 'Cache-Control': 'private, no-cache'}   # the browser asks again, and gets 304 if unchanged
    if request.headers.get('If-None-Match') == etag:
        return HttpResponseNotModified(headers=headers)
    return HttpResponse(data, content_type='image/jpeg', headers=headers)


def client_key(request):
    if request.user.is_authenticated:
        return f'user-{request.user.pk}'
    address = request.META.get('REMOTE_ADDR', 'unknown')
    if settings.SECURE_PROXY_SSL_HEADER:
        # On Render every request comes through its proxy, which puts the visitor's address first here
        address = request.META.get('HTTP_X_FORWARDED_FOR', address).split(',')[0].strip()
    return f'ip-{address}'


@require_POST
def chatbot(request):
    message = request.POST.get('message', '').strip()
    if not message:
        return JsonResponse({'reply': _('Please write a message.')})
    if is_rate_limited(client_key(request)):
        return JsonResponse({'reply': _('Too many messages. Please wait a minute.')})
    logged_in = request.user.is_authenticated
    reply = ask_gemini(message, logged_in)
    if reply is None:
        return JsonResponse({'reply': _('Sorry, I cannot answer right now. Please try again in a moment.')})
    reply, links = split_links(reply, logged_in)
    return JsonResponse({'reply': clean_reply(reply), 'links': links})
