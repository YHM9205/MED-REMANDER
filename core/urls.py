from django.contrib.auth.decorators import login_required
from django.urls import path
from django.views.generic import RedirectView
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('signup/', views.SignUp.as_view(), name='signup'),
    path('medicines/', views.MedicineList.as_view(), name='medicine-list'),
    path('medicines/delete-all/', views.medicine_delete_all, name='medicine-delete-all'),
    path('medicines/add/', views.MedicineCreate.as_view(), name='medicine-create'),
    path('medicines/<int:pk>/', views.MedicineDetail.as_view(), name='medicine-detail'),
    path(
        'medicines/<int:pk>/edit/',
        views.MedicineUpdate.as_view(),
        name='medicine-update',
    ),
    path(
        'medicines/<int:pk>/delete/',
        views.MedicineDelete.as_view(),
        name='medicine-delete',
    ),
    path('medicines/<int:pk>/doses/add/', views.dose_add, name='dose-add'),

    path('today/', login_required(RedirectView.as_view(pattern_name='medicine-list')), name='today'),
    path('doses/<int:pk>/take/', views.take_dose, name='dose-take'),
    path('history/', views.DoseHistory.as_view(), name='history'),
    path('appointments/', login_required(RedirectView.as_view(pattern_name='calendar')), name='appointment-list'),
    path(
        'appointments/add/',
        views.AppointmentCreate.as_view(),
        name='appointment-create',
    ),
    path(
        'appointments/<int:pk>/edit/',
        views.AppointmentUpdate.as_view(),
        name='appointment-update',
    ),
    path(
        'appointments/<int:pk>/delete/',
        views.AppointmentDelete.as_view(),
        name='appointment-delete',
    ),
    path('doctors/', views.DoctorList.as_view(), name='doctor-list'),
    path('doctors/add/', views.DoctorCreate.as_view(), name='doctor-create'),
    path('doctors/<int:pk>/edit/', views.DoctorUpdate.as_view(), name='doctor-update'),
    path(
        'doctors/<int:pk>/delete/', views.DoctorDelete.as_view(), name='doctor-delete'
    ),
    path('chatbot/', views.chatbot, name='chatbot'),
    path('play/', views.game, name='game'),
    path('calendar/', views.calendar_view, name='calendar'),
    path(
        'calendar/<int:year>/<int:month>/',
        views.calendar_view,
        name='calendar-month',
    ),
    path('card/', views.user_card, name='user-card'),
    path('card/picture/', views.avatar_image, name='avatar'),
    path('profile/', views.ProfileUpdate.as_view(), name='profile'),
    path('settings/', views.settings_page, name='settings'),
    path('settings/account/', views.AccountUpdate.as_view(), name='account'),
    path('settings/password/', views.PasswordChange.as_view(), name='password-change'),
    path('settings/export/', views.export_data, name='export-data'),
    path('settings/delete/', views.delete_account, name='delete-account'),
]
