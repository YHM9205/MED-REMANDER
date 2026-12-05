from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django.http import HttpRequest

from .forms import MedicineForm 
from .models import Medicine


def home(request):
    return render(request, 'home.html')


class SignUp(CreateView):
    form_class = UserCreationForm
    template_name = 'registration/signup.html'
    success_url = reverse_lazy('login')


class OwnedMedicineMixin(LoginRequiredMixin):
    request :HttpRequest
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
        return super().form_valid(form)


class MedicineUpdate(OwnedMedicineMixin, UpdateView):
    form_class = MedicineForm
    template_name = 'medicine_form.html'
    success_url = reverse_lazy('medicine-list')


class MedicineDelete(OwnedMedicineMixin, DeleteView):
    template_name = 'medicine_confirm_delete.html'
    success_url = reverse_lazy('medicine-list')