from difflib import SequenceMatcher

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AppointmentForm, DoctorForm, MedicineForm, SignUpForm
from .models import (
    Appointment,
    BotAnswer,
    Doctor,
    DoseLog,
    Medicine,
    normalize_bot_text,
)
from .services import build_schedule

TIPS = [
    'Drink water with your medicine unless your doctor says otherwise.',
    'Keep your medicines in a cool, dry place, away from direct sun.',
    'Rest is part of getting better. Try to sleep early tonight.',
    'Take your medicine at the same time every day, it becomes a habit.',
    'Never stop an antibiotic early, even if you feel better.',
    'A short walk can lift your mood and your energy.',
    'Write down any question for your doctor before the appointment.',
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


def _clock_reply(message):
    """Answer date/time questions with the real current time."""
    text = normalize_bot_text(message)
    words = set(text.split())
    now = timezone.localtime()
    asks_time = (
        'ساعه كم' in text or 'كم الساعه' in text or 'الوقت' in words
        or text in ('time', 'what time is it', 'what is the time')
    )
    asks_date = (
        'تاريخ' in words or 'التاريخ' in words
        or text in ('date', 'what is the date', 'today date', 'what is today date')
    )
    if asks_time:
        return f'الساعة الحين {now:%I:%M %p}.'
    if asks_date:
        return f'تاريخ اليوم {now:%Y-%m-%d}.'
    return None


def bot_reply(user, message):
    clock = _clock_reply(message)
    if clock:
        return clock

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
        return JsonResponse({'reply': 'Please write a message.'})
    return JsonResponse({'reply': bot_reply(request.user, message)})