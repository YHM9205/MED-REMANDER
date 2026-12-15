from datetime import date, time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import MedicineForm
from .models import Appointment, BotAnswer, Doctor, DoseLog, Medicine, Profile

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
            'name': 'Test', 'dosage': '100 mg', 'unit': 'tablet', 'quantity': 6, 'dose_amount': 1,
            'times_per_day': 2, 'schedule_mode': 'auto',
            'start_date': date.today().isoformat(), 'first_dose_time': '08:00',
        })
        medicine = Medicine.objects.get(name='Test')
        self.assertEqual(medicine.owner, self.alice)
        self.assertEqual(medicine.doses.count(), 6) # type: ignore


class FormTests(TestCase):
    def test_quantity_smaller_than_one_dose_is_rejected(self):
        form = MedicineForm(data={
            'name': 'X', 'dosage': '1 mg', 'unit': 'tablet', 'quantity': 2, 'dose_amount': 900,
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


def years_ago(n):
    today = timezone.localdate()
    return date(today.year - n, today.month, min(today.day, 28))


class ProfileTests(TestCase):
    def make(self, birth_date):
        user = User.objects.create_user('u%s' % User.objects.count(), password='pass12345')
        return Profile.objects.create(user=user, birth_date=birth_date)

    def test_age_is_calculated_from_birth_date(self):
        self.assertEqual(self.make(years_ago(20)).age, 20)

    def test_no_birth_date_means_no_age(self):
        self.assertIsNone(self.make(None).age)

    def test_age_groups(self):
        self.assertEqual(self.make(years_ago(8)).age_group, 'child')
        self.assertEqual(self.make(years_ago(15)).age_group, 'teen')
        self.assertEqual(self.make(years_ago(30)).age_group, 'adult')
        self.assertEqual(self.make(years_ago(70)).age_group, 'senior')


class SignUpTests(TestCase):
    data = {
        'username': 'newuser', 'password1': 'Str0ngPass!234',
        'password2': 'Str0ngPass!234',
    }

    def test_signup_creates_profile_with_birth_date(self):
        birth = years_ago(25)
        self.client.post(reverse('signup'), {**self.data, 'birth_date': birth.isoformat()})
        user = User.objects.get(username='newuser')
        self.assertEqual(user.profile.birth_date, birth)

    def test_signup_requires_birth_date(self):
        response = self.client.post(reverse('signup'), self.data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())


class DoctorOwnershipTests(BaseCase):
    def test_other_user_gets_404_on_doctor_pages(self):
        self.client.login(username='bob', password='pass12345')
        for name in ('doctor-update', 'doctor-delete'):
            response = self.client.get(reverse(name, args=[self.doctor.pk]))
            self.assertEqual(response.status_code, 404)

    def test_doctor_list_shows_only_my_doctors(self):
        Doctor.objects.create(owner=self.bob, name='Dr Bob')
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('doctor-list'))
        self.assertContains(response, 'Dr A')
        self.assertNotContains(response, 'Dr Bob')

    def test_appointment_form_only_offers_my_doctors(self):
        from .forms import AppointmentForm
        Doctor.objects.create(owner=self.bob, name='Dr Bob')
        form = AppointmentForm(user=self.alice)
        self.assertEqual(list(form.fields['doctor'].queryset), [self.doctor])


class ChatbotTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alice', password='pass12345')

    def ask(self, message):
        return self.client.post(reverse('chatbot'), {'message': message})

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(reverse('chatbot')).status_code, 405)

    def test_approved_keyword_gets_its_answer(self):
        BotAnswer.objects.create(topic='Zoo', keywords='zebra', content='Stripes!', approved=True)
        response = self.ask('tell me about a zebra')
        self.assertEqual(response.json()['reply'], 'Stripes!')

    def test_unapproved_answer_is_ignored(self):
        BotAnswer.objects.create(topic='Zoo', keywords='zebra', content='Stripes!', approved=False)
        response = self.ask('tell me about a zebra')
        self.assertNotEqual(response.json()['reply'], 'Stripes!')

    def test_guest_only_answer_is_hidden_from_logged_in_users(self):
        BotAnswer.objects.create(
            topic='Zoo', keywords='zebra', content='Stripes!', audience='guest', approved=True)
        self.client.login(username='alice', password='pass12345')
        self.assertNotEqual(self.ask('zebra').json()['reply'], 'Stripes!')
        self.client.logout()
        self.assertEqual(self.ask('zebra').json()['reply'], 'Stripes!')

    def test_empty_message_gets_a_reply(self):
        self.assertIn('reply', self.ask('   ').json())


class CalendarTests(BaseCase):
    def test_calendar_requires_login(self):
        response = self.client.get(reverse('calendar'))
        self.assertEqual(response.status_code, 302)

    def test_calendar_shows_my_appointments_but_not_other_users(self):
        other_doctor = Doctor.objects.create(owner=self.bob, name='Dr Bob')
        Appointment.objects.create(
            owner=self.bob,
            doctor=other_doctor,
            appointment_time=timezone.now() + timedelta(days=2),
            location='Other clinic',
        )
        self.client.login(username='alice', password='pass12345')

        response = self.client.get(reverse('calendar'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Dr A')
        self.assertNotContains(response, 'Dr Bob')

    def test_calendar_rejects_invalid_month(self):
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('calendar-month', args=[2026, 13]))
        self.assertEqual(response.status_code, 404)


class LanguageAndThemeTests(TestCase):
    def test_home_is_english_by_default(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'dir="ltr"')
        self.assertContains(response, 'Welcome to MED-Reminder')

    def test_home_in_arabic_is_right_to_left(self):
        response = self.client.get(reverse('home'), headers={'accept-language': 'ar'})
        self.assertContains(response, 'dir="rtl"')
        self.assertNotContains(response, 'Welcome to MED-Reminder')

    def test_language_switch_is_remembered(self):
        self.client.post(reverse('set_language'), {'language': 'ar', 'next': '/'})
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'dir="rtl"')

    def test_theme_toggle_is_on_every_page(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'id="theme-toggle"')
