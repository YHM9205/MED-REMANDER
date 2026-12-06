from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AppointmentForm, MedicineForm
from .models import Appointment, DoseLog, Medicine
from .services import build_schedule



def home(request):
    return render(request, 'home.html')


class SignUp(CreateView):
    form_class = UserCreationForm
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
        response = super().form_valid(form)
        build_schedule(self.object)
        return response


class MedicineDelete(OwnedMedicineMixin, DeleteView):
    template_name = 'medicine_confirm_delete.html'
    success_url = reverse_lazy('medicine-list')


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

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class AppointmentUpdate(OwnedAppointmentMixin, UpdateView):
    form_class = AppointmentForm
    template_name = 'appointment_form.html'
    success_url = reverse_lazy('appointment-list')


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