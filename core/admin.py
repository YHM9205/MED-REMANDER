from django.contrib import admin
from .models import Appointment, BotAnswer, Doctor, DoseLog, Medicine, Profile


class DoseLogInline(admin.TabularInline):
    model = DoseLog
    extra = 0


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'quantity', 'dose_amount', 'times_per_day', 'days_left')
    list_filter = ('owner', 'schedule_mode')
    inlines = [DoseLogInline]


@admin.register(DoseLog)
class DoseLogAdmin(admin.ModelAdmin):
    list_display = ('medicine', 'scheduled_time', 'taken')
    list_filter = ('medicine', 'taken')


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('doctor', 'owner', 'appointment_time', 'location')


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'birth_date', 'age')
    search_fields = ('user__username', 'user__email')


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('name', 'specialty', 'contact_info', 'owner')


@admin.register(BotAnswer)
class BotAnswerAdmin(admin.ModelAdmin):
    list_display = ('topic', 'audience', 'approved', 'owner')
    list_filter = ('audience', 'approved')
    search_fields = ('topic', 'keywords', 'content')
