from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView
from .models import Medicine


def home(request):
    return render(request, 'home.html')


class SignUp(CreateView):
    form_class = UserCreationForm
    template_name = 'registration/signup.html'
    success_url = reverse_lazy('login')
    
class MedicineList(LoginRequiredMixin, ListView):
    model = Medicine
    template_name = 'medicine_list.html'

    def get_queryset(self):
        return Medicine.objects.filter(owner=self.request.user)