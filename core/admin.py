from django.contrib import admin
from .limits import AdminLoginForm
from .models import Appointment, Doctor, DoseLog, Medicine, Profile


admin.site.login_form = AdminLoginForm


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
    list_display = ('title', 'kind', 'owner', 'appointment_time', 'location')
    list_filter = ('kind',)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'birth_date', 'age')
    search_fields = ('user__username', 'user__email')


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('name', 'specialty', 'contact_info', 'owner')
