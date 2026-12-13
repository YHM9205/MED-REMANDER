from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AppointmentForm, MedicineForm, SignUpForm, DoctorForm
from .models import Appointment, DoseLog, Medicine, Doctor, BotAnswer
from .services import build_schedule
from django.http import JsonResponse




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

    def form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs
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
        kwargs = self.get_form_kwargs()
        kwargs['user'] = self.request.user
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

def bot_reply(user, message):
    for answer in BotAnswer.objects.filter(approved=True):
        if answer.matches(user, message):
            return answer.content
    return "Sorry, I don't know that yet."


@require_POST
def chatbot(request):
    message = request.POST.get('message', '')[:300]
    return JsonResponse({'reply': bot_reply(request.user, message)})