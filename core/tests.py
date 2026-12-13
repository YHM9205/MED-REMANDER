from datetime import date, time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import MedicineForm
from .models import Appointment, Doctor, DoseLog, Medicine

User = get_user_model()


class BaseCase(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user('alice', password='pass12345')
        self.bob = User.objects.create_user('bob', password='pass12345')
        self.med = Medicine.objects.create(
            owner=self.alice, name='Panadol', dosage='500 mg', quantity=10,
            dose_amount=2, times_per_day=2, start_date=date.today(),
            first_dose_time=time(8, 0),
        )
        self.dose = DoseLog.objects.create(
            medicine=self.med, scheduled_time=timezone.now() + timedelta(hours=1))
        self.doctor = Doctor.objects.create(owner=self.alice, name='Dr A')
        self.appt = Appointment.objects.create(
            owner=self.alice, doctor=self.doctor,
            appointment_time=timezone.now() + timedelta(days=1), location='Clinic')


class LoginRequiredTests(BaseCase):
    def test_visitor_is_redirected(self):
        for name in ['medicine-list', 'today', 'history', 'appointment-list']:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn('/accounts/login/', response['Location'])


class OwnershipTests(BaseCase):
    def test_other_user_gets_404_on_medicine_pages(self):
        self.client.login(username='bob', password='pass12345')
        for name in ['medicine-detail', 'medicine-update', 'medicine-delete']:
            response = self.client.get(reverse(name, args=[self.med.pk]))
            self.assertEqual(response.status_code, 404, name)

    def test_other_user_cannot_see_medicine_in_list(self):
        self.client.login(username='bob', password='pass12345')
        response = self.client.get(reverse('medicine-list'))
        self.assertNotContains(response, 'Panadol')

    def test_other_user_cannot_take_dose(self):
        self.client.login(username='bob', password='pass12345')
        response = self.client.post(reverse('dose-take', args=[self.dose.pk]))
        self.assertEqual(response.status_code, 404)
        self.dose.refresh_from_db()
        self.med.refresh_from_db()
        self.assertFalse(self.dose.taken)
        self.assertEqual(self.med.quantity, 10)

    def test_other_user_gets_404_on_appointment_pages(self):
        self.client.login(username='bob', password='pass12345')
        for name in ['appointment-update', 'appointment-delete']:
            response = self.client.get(reverse(name, args=[self.appt.pk]))
            self.assertEqual(response.status_code, 404, name)


class TakeDoseTests(BaseCase):
    def test_taking_a_dose_lowers_stock_once(self):
        self.client.login(username='alice', password='pass12345')
        url = reverse('dose-take', args=[self.dose.pk])
        self.client.post(url)
        self.client.post(url)  # double click
        self.dose.refresh_from_db()
        self.med.refresh_from_db()
        self.assertTrue(self.dose.taken)
        self.assertIsNotNone(self.dose.taken_at)
        self.assertEqual(self.med.quantity, 8)

    def test_get_is_not_allowed(self):
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('dose-take', args=[self.dose.pk]))
        self.assertEqual(response.status_code, 405)


class ScheduleTests(BaseCase):
    def test_creating_a_medicine_builds_doses(self):
        self.client.login(username='alice', password='pass12345')
        self.client.post(reverse('medicine-create'), {
            'name': 'Test', 'dosage': '100 mg', 'quantity': 6, 'dose_amount': 1,
            'times_per_day': 2, 'schedule_mode': 'auto',
            'start_date': date.today().isoformat(), 'first_dose_time': '08:00',
        })
        medicine = Medicine.objects.get(name='Test')
        self.assertEqual(medicine.owner, self.alice)
        self.assertEqual(medicine.doses.count(), 6) # type: ignore


class FormTests(TestCase):
    def test_quantity_smaller_than_one_dose_is_rejected(self):
        form = MedicineForm(data={
            'name': 'X', 'dosage': '1 mg', 'quantity': 2, 'dose_amount': 900,
            'times_per_day': 2, 'schedule_mode': 'auto',
            'start_date': '2026-12-06', 'first_dose_time': '08:00',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('quantity', form.errors)

class HomePageTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user('alice', password='pass12345')
        self.bob = User.objects.create_user('bob', password='pass12345')

    def test_home_shows_tip_for_visitors(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tip of the day')

    def test_home_shows_only_my_next_appointment(self):
        soon = timezone.now() + timedelta(days=1)
        mine = Doctor.objects.create(owner=self.alice, name='Dr Mine')
        other = Doctor.objects.create(owner=self.bob, name='Dr Other')
        Appointment.objects.create(owner=self.alice, doctor=mine, appointment_time=soon, location='A')
        Appointment.objects.create(owner=self.bob, doctor=other, appointment_time=soon, location='B')
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Dr Mine')
        self.assertNotContains(response, 'Dr Other')
