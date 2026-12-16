import calendar
from datetime import date
from difflib import SequenceMatcher

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AppointmentForm, DoctorForm, MedicineForm, ProfileForm, SignUpForm
from .models import (
    Appointment,
    BotAnswer,
    Doctor,
    DoseLog,
    Medicine,
    Profile,
    normalize_bot_text,
)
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


class SignUp(CreateView):
    form_class = SignUpForm
    template_name = 'registration/signup.html'
    success_url = reverse_lazy('login')


@login_required
def calendar_view(request, year=None, month=None):
    today = timezone.localdate()
    year = today.year if year is None else year
    month = today.month if month is None else month
    if not 1 <= year <= 9999 or not 1 <= month <= 12:
        raise Http404('Calendar month does not exist.')

    weeks = calendar.Calendar(firstweekday=calendar.MONDAY).monthdatescalendar(year, month)
    appointments_by_day = {}
    appointments = Appointment.objects.filter(
        owner=request.user,
        appointment_time__year=year,
        appointment_time__month=month,
    ).select_related('doctor').order_by('appointment_time')
    for appointment in appointments:
        appointment_day = timezone.localtime(appointment.appointment_time).date()
        appointments_by_day.setdefault(appointment_day, []).append(appointment)

    rows = [
        [(day, appointments_by_day.get(day, [])) for day in week]
        for week in weeks
    ]
    previous_month = (year, month - 1) if month > 1 else (year - 1, 12)
    next_month = (year, month + 1) if month < 12 else (year + 1, 1)

    return render(request, 'calendar.html', {
        'rows': rows,
        'year': year,
        'month': month,
        'month_name': calendar.month_name[month],
        'month_date': date(year, month, 1),
        'weekdays': [_('Mon'), _('Tue'), _('Wed'), _('Thu'), _('Fri'), _('Sat'), _('Sun')],
        'today': today,
        'prev': previous_month,
        'next': next_month,
    })


class ProfileUpdate(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = 'profile_form.html'
    success_url = reverse_lazy('home')

    def get_object(self):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return profile

class OwnedMedicineMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Medicine.objects.filter(owner=self.request.user)


class MedicineList(OwnedMedicineMixin, ListView):
    template_name = 'medicine_list.html'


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


class MedicineDelete(OwnedMedicineMixin, DeleteView):
    template_name = 'medicine_confirm_delete.html'
    success_url = reverse_lazy('medicine-list')


class OwnedDoctorMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Doctor.objects.filter(owner=self.request.user).order_by('name')


class DoctorList(OwnedDoctorMixin, ListView):
    template_name = 'doctor_list.html'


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


class TodayDoses(LoginRequiredMixin, ListView):
    template_name = 'today.html'
    context_object_name = 'doses'

    def get_queryset(self):
        return DoseLog.objects.filter(
            medicine__owner=self.request.user,
            scheduled_time__date=timezone.localdate(),
        ).select_related('medicine')


class OwnedAppointmentMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Appointment.objects.filter(owner=self.request.user).order_by('appointment_time')


class AppointmentList(OwnedAppointmentMixin, ListView):
    template_name = 'appointment_list.html'


class AppointmentCreate(LoginRequiredMixin, CreateView):
    form_class = AppointmentForm
    template_name = 'appointment_form.html'
    success_url = reverse_lazy('appointment-list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class AppointmentUpdate(OwnedAppointmentMixin, UpdateView):
    form_class = AppointmentForm
    template_name = 'appointment_form.html'
    success_url = reverse_lazy('appointment-list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs


class AppointmentDelete(OwnedAppointmentMixin, DeleteView):
    template_name = 'appointment_confirm_delete.html'
    success_url = reverse_lazy('appointment-list')


class DoseHistory(LoginRequiredMixin, ListView):
    template_name = 'history.html'
    context_object_name = 'doses'

    def get_queryset(self):
        return DoseLog.objects.filter(
            medicine__owner=self.request.user,
            scheduled_time__lt=timezone.now(),
        ).select_related('medicine').order_by('-scheduled_time')


@login_required
@require_POST
def take_dose(request, pk):
    dose = get_object_or_404(DoseLog, pk=pk, medicine__owner=request.user)
    if not dose.taken:
        dose.taken = True
        dose.taken_at = timezone.now()
        dose.save()
        medicine = dose.medicine
        medicine.quantity = max(medicine.quantity - medicine.dose_amount, 0)
        medicine.save(update_fields=['quantity'])
    return redirect('today')


def _allowed_answers(user):
    allowed = []
    for answer in BotAnswer.objects.filter(approved=True):
        if answer.audience == 'guest' and user.is_authenticated:
            continue
        if answer.audience == 'user' and not user.is_authenticated:
            continue
        allowed.append(answer)
    return allowed


def _closest_answer(user, message):
    allowed = _allowed_answers(user)
    if not allowed:
        return None

    norm_msg = normalize_bot_text(message)
    msg_words = set(norm_msg.split())

    best_answer = None
    best_score = -1.0

    for answer in allowed:
        candidate = normalize_bot_text(f'{answer.topic} {answer.keywords}')
        cand_words = set(candidate.split())
        union_words = msg_words | cand_words
        overlap = len(msg_words & cand_words) / len(union_words) if union_words else 0.0
        ratio = SequenceMatcher(None, norm_msg, candidate).ratio()
        score = max(ratio, overlap * 0.9 + ratio * 0.2)

        if score > best_score:
            best_score = score
            best_answer = answer

    if best_score < 0.5:
        return None
    return best_answer


def bot_reply(user, message):
    for answer in _allowed_answers(user):
        if answer.matches(user, message):
            return answer.content

    closest = _closest_answer(user, message)
    if closest:
        return closest.content

    return 'هلا والله طال عمرك، حاضرين نساعدك في الأدوية، الجرعات، والمواعيد (appointments).'


@require_POST
def chatbot(request):
    message = request.POST.get('message', '').strip()
    if not message:
        return JsonResponse({'reply': _('Please write a message.')})
    return JsonResponse({'reply': bot_reply(request.user, message)})