import json
from datetime import date, time, timedelta
from time import sleep
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import chatbot, push
from .forms import MedicineForm
from .models import Appointment, Doctor, DoseLog, GoogleAccount, Medicine, Profile, PushSubscription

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
        self.client.post(url)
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


class GameTests(BaseCase):
    def test_game_has_pause_and_stop(self):
        page = self.client.get(reverse('game'))
        self.assertContains(page, 'id="game-pause"')
        self.assertContains(page, 'id="game-stop"')

    def test_everyone_can_open_the_game_from_home(self):
        for logged_in in (False, True):
            if logged_in:
                self.client.login(username='alice', password='pass12345')
            self.assertContains(self.client.get(reverse('home')), reverse('game'))
            self.assertContains(self.client.get(reverse('game')), 'game-canvas')


class ProfileTests(TestCase):
    def make(self, birth_date):
        user = User.objects.create_user('u%s' % User.objects.count(), password='pass12345')
        return Profile.objects.create(user=user, birth_date=birth_date)

    def test_age_is_calculated_from_birth_date(self):
        self.assertEqual(self.make(years_ago(20)).age, 20)

    def test_no_birth_date_means_no_age(self):
        self.assertIsNone(self.make(None).age)


class BigInterfaceTests(BaseCase):
    def test_only_users_aged_60_and_over_get_the_big_interface(self):
        self.client.login(username='alice', password='pass12345')
        profile = Profile.objects.create(user=self.alice, birth_date=years_ago(59))
        self.assertNotContains(self.client.get(reverse('home')), 'big-ui')
        profile.birth_date = years_ago(60)
        profile.save()
        self.assertContains(self.client.get(reverse('home')), 'big-ui')


class SignUpTests(TestCase):
    data = {
        'username': 'newuser', 'email': 'new@example.com',
        'password1': 'Str0ngPass!234', 'password2': 'Str0ngPass!234',
    }

    def test_signup_requires_email(self):
        data = {k: v for k, v in self.data.items() if k != 'email'}
        data['birth_date'] = years_ago(25).isoformat()
        response = self.client.post(reverse('signup'), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_signup_creates_profile_with_birth_date(self):
        birth = years_ago(25)
        self.client.post(reverse('signup'), {
            **self.data, 'birth_date': birth.isoformat(), 'agree_terms': 'on', 'agree_data': 'on'})
        user = User.objects.get(username='newuser')
        self.assertEqual(user.profile.birth_date, birth)

    def test_signup_works_without_a_birth_date(self):
        self.client.post(reverse('signup'), {**self.data, 'agree_terms': 'on', 'agree_data': 'on'})
        profile = Profile.objects.get()
        self.assertIsNone(profile.birth_date)
        self.assertIsNotNone(profile.agreed_at)

    def test_signup_needs_both_agreements(self):
        for only in ('agree_terms', 'agree_data'):
            self.client.post(reverse('signup'), {**self.data, only: 'on'})
            self.assertEqual(User.objects.count(), 0, only)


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

    def test_shared_doctor_can_be_picked_but_not_changed(self):
        from .forms import AppointmentForm
        shared = Doctor.objects.create(name='Dr Shared')
        self.client.login(username='bob', password='pass12345')
        self.assertContains(self.client.get(reverse('doctor-list')), 'Dr Shared')
        self.assertIn(shared, AppointmentForm(user=self.bob).fields['doctor'].queryset)
        for name in ('doctor-update', 'doctor-delete'):
            self.assertEqual(self.client.post(reverse(name, args=[shared.pk])).status_code, 404)


class ChatbotTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alice', password='pass12345')

    def ask(self, message):
        return self.client.post(reverse('chatbot'), {'message': message})

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(reverse('chatbot')).status_code, 405)

    def test_reply_comes_from_gemini(self):
        from unittest.mock import patch
        with patch('core.views.ask_gemini', return_value='Hello from Gemini'):
            self.assertEqual(self.ask('hi').json()['reply'], 'Hello from Gemini')

    def test_reply_has_no_addresses_or_markdown(self):
        from core.chatbot import clean_reply
        self.assertEqual(clean_reply('Open **Settings** (`/settings/`) now'), 'Open Settings now')
        self.assertEqual(clean_reply('Take 1/2 pill at 8/12/2026'), 'Take 1/2 pill at 8/12/2026')

    def test_reply_gets_buttons_only_for_known_pages(self):
        from unittest.mock import patch
        with patch('core.views.ask_gemini', return_value='Press it. [[signup]] [[evil]] [[settings]] [[history]]'):
            data = self.ask('hi').json()
        self.assertEqual(data['reply'], 'Press it.')
        self.assertEqual([link['url'] for link in data['links']], [reverse('signup'), reverse('settings')])

    def test_each_visitor_has_their_own_limit_behind_the_proxy(self):
        from unittest.mock import patch
        from django.core.cache import cache
        cache.clear()
        proxy = ('HTTP_X_FORWARDED_PROTO', 'https')
        with self.settings(SECURE_PROXY_SSL_HEADER=proxy), patch('core.views.ask_gemini', return_value='ok') as fake:
            for _ in range(32):
                self.client.post(reverse('chatbot'), {'message': 'hi'}, HTTP_CF_CONNECTING_IP='1.1.1.1',
                                 HTTP_X_FORWARDED_FOR=f'9.9.9.{_}')
            self.client.post(reverse('chatbot'), {'message': 'hi'}, HTTP_CF_CONNECTING_IP='2.2.2.2')
            self.assertEqual(fake.call_count, 31)
        cache.clear()

    def test_logged_in_user_gets_no_login_or_signup_buttons(self):
        from unittest.mock import patch
        with patch('core.views.ask_gemini', return_value='Go. [[login]] [[signup]] [[settings]]'):
            self.client.login(username='alice', password='pass12345')
            data = self.ask('hi').json()
        self.assertEqual([link['url'] for link in data['links']], [reverse('settings')])

    def test_failure_gives_a_friendly_reply(self):
        from unittest.mock import patch
        with patch('core.views.ask_gemini', return_value=None):
            self.assertIn('reply', self.ask('hi').json())

    def test_empty_message_does_not_call_gemini(self):
        from unittest.mock import patch
        with patch('core.views.ask_gemini') as fake:
            self.assertIn('reply', self.ask('   ').json())
            fake.assert_not_called()

    def test_too_many_messages_are_blocked(self):
        from unittest.mock import patch
        from django.core.cache import cache
        cache.clear()
        with patch('core.views.ask_gemini', return_value='ok') as fake:
            for _ in range(30):
                self.ask('hi')
            self.ask('hi')
            self.assertEqual(fake.call_count, 30)
        cache.clear()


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


class SettingsTests(BaseCase):
    def test_settings_pages_need_login(self):
        for name in ('settings', 'account', 'password-change', 'export-data', 'delete-account'):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn('/accounts/login/', response['Location'])

    def test_settings_page_has_no_copy_of_the_card_options(self):
        self.client.login(username='alice', password='pass12345')
        page = self.client.get(reverse('settings'))
        self.assertNotContains(page, reverse('account'))
        self.assertNotContains(page, reverse('password-change'))
        self.assertNotContains(page, 'name="language"')

    def test_settings_page_opens(self):
        self.client.login(username='alice', password='pass12345')
        self.assertContains(self.client.get(reverse('settings')), 'Delete my account')

    def test_change_username_and_email(self):
        self.client.login(username='alice', password='pass12345')
        self.client.post(reverse('account'), {'username': 'alice2', 'email': 'a@example.com'})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.username, 'alice2')
        self.assertEqual(self.alice.email, 'a@example.com')

    def test_card_page_has_name_and_email_inputs(self):
        self.client.login(username='alice', password='pass12345')
        page = self.client.get(reverse('user-card'))
        self.assertContains(page, 'name="username"')
        self.assertContains(page, 'name="email"')
        self.assertRedirects(
            self.client.post(reverse('account'), {'username': 'alice', 'email': 'new@example.com'}),
            reverse('user-card'))

    def test_cannot_take_an_existing_username(self):
        self.client.login(username='alice', password='pass12345')
        self.client.post(reverse('account'), {'username': 'bob', 'email': ''})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.username, 'alice')

    def test_change_password(self):
        self.client.login(username='alice', password='pass12345')
        self.client.post(reverse('password-change'), {
            'old_password': 'pass12345',
            'new_password1': 'N3w-str0ng-pass',
            'new_password2': 'N3w-str0ng-pass',
        })
        self.alice.refresh_from_db()
        self.assertTrue(self.alice.check_password('N3w-str0ng-pass'))

    def test_export_has_only_my_data(self):
        Medicine.objects.create(
            owner=self.bob, name='BobsSecretMed', dosage='1 mg', quantity=5,
            dose_amount=1, times_per_day=1, start_date=date.today(),
            first_dose_time=time(8, 0),
        )
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('export-data'))
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertContains(response, 'Panadol')
        self.assertNotContains(response, 'BobsSecretMed')

    def test_delete_needs_password_and_word(self):
        self.client.login(username='alice', password='pass12345')
        self.client.post(reverse('delete-account'), {'confirm': 'DELETE', 'password': 'wrong'})
        self.client.post(reverse('delete-account'), {'confirm': 'no', 'password': 'pass12345'})
        self.assertTrue(User.objects.filter(username='alice').exists())

    def test_delete_account_removes_everything_of_mine_only(self):
        self.client.login(username='alice', password='pass12345')
        response = self.client.post(
            reverse('delete-account'), {'confirm': 'DELETE', 'password': 'pass12345'})
        self.assertRedirects(response, reverse('home'))
        self.assertFalse(User.objects.filter(username='alice').exists())
        self.assertFalse(Medicine.objects.filter(name='Panadol').exists())
        self.assertFalse(DoseLog.objects.exists())
        self.assertFalse(Doctor.objects.filter(name='Dr A').exists())
        self.assertFalse(Appointment.objects.exists())
        self.assertTrue(User.objects.filter(username='bob').exists())


class UserCardTests(BaseCase):
    def test_user_card_requires_login(self):
        response = self.client.get(reverse('user-card'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])

    def test_user_card_shows_account_and_actions(self):
        self.alice.email = 'alice@example.com'
        self.alice.save()
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('user-card'))
        self.assertContains(response, 'alice@example.com')
        self.assertContains(response, reverse('password-change'))
        self.assertContains(response, reverse('history'))
        self.assertContains(response, 'id="theme-toggle"')
        self.assertContains(response, 'action="%s"' % reverse('logout'))

    def test_logout_works_with_post(self):
        self.client.login(username='alice', password='pass12345')
        response = self.client.post(reverse('logout'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse('user-card')).status_code, 302)

    def test_nav_renders_for_guest_and_user(self):
        guest = self.client.get(reverse('login'))
        self.assertContains(guest, reverse('signup'))
        self.client.login(username='alice', password='pass12345')
        self.assertContains(self.client.get(reverse('medicine-list')), reverse('user-card'))


class PasswordResetTests(BaseCase):
    def test_login_page_links_to_reset(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, reverse('password_reset'))

    def test_reset_sends_email_with_link(self):
        from django.core import mail
        self.alice.email = 'alice@example.com'
        self.alice.save()
        response = self.client.post(reverse('password_reset'), {'email': 'alice@example.com'})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/accounts/reset/', mail.outbox[0].body)

    def test_unknown_email_gets_same_answer_and_no_mail(self):
        from django.core import mail
        response = self.client.post(reverse('password_reset'), {'email': 'nobody@example.com'})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)

    def test_reset_link_sets_new_password(self):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        uid = urlsafe_base64_encode(force_bytes(self.alice.pk))
        token = default_token_generator.make_token(self.alice)
        url = reverse('password_reset_confirm', args=[uid, token])
        response = self.client.get(url, follow=True)
        post_url = response.redirect_chain[-1][0] if response.redirect_chain else url
        self.client.post(post_url, {'new_password1': 'Brand-New-Pass-77', 'new_password2': 'Brand-New-Pass-77'})
        self.assertTrue(self.client.login(username='alice', password='Brand-New-Pass-77'))


class SidebarTests(BaseCase):
    def test_navbar_has_burger_sidebar_and_profile_on_top(self):
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('medicine-list'))
        self.assertContains(response, 'id="menuBtn"')
        self.assertContains(response, 'class="nav-links"')
        self.assertContains(response, 'id="backdrop"')
        self.assertContains(response, 'width=device-width')
        self.assertContains(response, 'class="nav-profile"')
        for name in ('medicine-list', 'calendar', 'doctor-list'):
            self.assertContains(response, 'href="%s"' % reverse(name))
        for name in ('today', 'history', 'appointment-list'):
            self.assertNotContains(response, 'href="%s"' % reverse(name))

    def test_guest_sidebar_has_login_and_signup(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'class="nav-links"')
        self.assertContains(response, reverse('login'))
        self.assertContains(response, reverse('signup'))
        self.assertNotContains(response, reverse('medicine-list'))


class ExportDoctorTests(BaseCase):
    def test_export_shows_the_chosen_doctor_name(self):
        Appointment.objects.create(
            owner=self.alice, doctor=self.doctor,
            appointment_time=timezone.now() + timedelta(days=1), location='Clinic')
        self.client.login(username='alice', password='pass12345')
        response = self.client.get(reverse('export-data'))
        self.assertEqual(response.json()['appointments'][0]['doctor'], 'Dr A')


class SearchTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.client.login(username='alice', password='pass12345')

    def test_medicine_search_by_name_shows_only_matches(self):
        vitamin = Medicine.objects.create(
            owner=self.alice, name='Vitamin C', dosage='1 g', quantity=5,
            start_date=timezone.localdate(), first_dose_time='08:00')
        response = self.client.get(reverse('medicine-list'), {'q': 'vit'})
        self.assertContains(response, reverse('medicine-detail', args=[vitamin.pk]))
        self.assertNotContains(response, reverse('medicine-detail', args=[self.med.pk]))

    def test_search_with_no_match_says_so(self):
        response = self.client.get(reverse('medicine-list'), {'q': 'zzz'})
        self.assertContains(response, 'Nothing matches your search.')

    def test_search_never_shows_another_users_medicine(self):
        response = self.client.get(reverse('medicine-list'), {'q': 'SecretMed'})
        self.assertNotContains(response, 'BobsSecretMed')

    def test_doctor_search_by_name_or_specialty(self):
        Doctor.objects.create(owner=self.alice, name='Dr Noor', specialty='Eyes')
        response = self.client.get(reverse('doctor-list'), {'q': 'eyes'})
        self.assertContains(response, 'Dr Noor')
        self.assertNotContains(response, '<strong>Dr A</strong>')

    def test_history_search_by_medicine_name(self):
        DoseLog.objects.create(medicine=self.med, scheduled_time=timezone.now() - timedelta(days=1))
        self.assertContains(self.client.get(reverse('history'), {'q': 'pana'}), 'Panadol')
        self.assertContains(self.client.get(reverse('history'), {'q': 'zzz'}), 'Nothing matches')


class MergedPagesTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.client.login(username='alice', password='pass12345')

    def test_medicines_page_shows_todays_doses(self):
        DoseLog.objects.create(medicine=self.med, scheduled_time=timezone.now())
        response = self.client.get(reverse('medicine-list'))
        self.assertContains(response, reverse('dose-take', args=[DoseLog.objects.filter(
            scheduled_time__date=timezone.localdate()).first().pk]))

    def test_old_today_and_appointments_pages_redirect(self):
        self.assertRedirects(self.client.get(reverse('today')), reverse('medicine-list'))
        self.assertRedirects(self.client.get(reverse('appointment-list')), reverse('calendar'))

    def test_taking_a_dose_returns_to_medicines(self):
        response = self.client.post(reverse('dose-take', args=[self.dose.pk]))
        self.assertRedirects(response, reverse('medicine-list'))

    def test_calendar_lists_todays_and_upcoming_appointments(self):
        Appointment.objects.create(
            owner=self.alice, doctor=self.doctor, location='Today clinic',
            appointment_time=timezone.now())
        response = self.client.get(reverse('calendar'))
        self.assertContains(response, 'Today clinic')
        self.assertContains(response, reverse('appointment-update', args=[Appointment.objects.first().pk]))

    def test_saving_an_appointment_returns_to_calendar(self):
        response = self.client.post(reverse('appointment-create'), {
            'doctor': self.doctor.pk, 'appointment_time': '2030-01-01T10:00', 'location': 'Clinic'})
        self.assertRedirects(response, reverse('calendar'))


def png_bytes():
    import io
    from PIL import Image
    buffer = io.BytesIO()
    Image.new('RGB', (4, 4), 'blue').save(buffer, 'PNG')
    return buffer.getvalue()


class AvatarTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.client.login(username='alice', password='pass12345')

    def upload(self, name, data, content_type='image/png'):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return self.client.post(reverse('user-card'), {'avatar': SimpleUploadedFile(name, data, content_type)})

    def test_valid_picture_is_saved_in_the_database_and_shown(self):
        response = self.upload('me.png', png_bytes())
        self.assertRedirects(response, reverse('user-card'))
        self.alice.profile.refresh_from_db()
        self.assertTrue(self.alice.profile.has_avatar)
        self.assertContains(self.client.get(reverse('home')), reverse('avatar'))
        picture = self.client.get(reverse('avatar'))
        self.assertEqual(picture.status_code, 200)
        self.assertEqual(picture['Content-Type'], 'image/jpeg')

    def test_picture_is_not_downloaded_again_when_unchanged(self):
        self.upload('me.png', png_bytes())
        first = self.client.get(reverse('avatar'))
        again = self.client.get(reverse('avatar'), HTTP_IF_NONE_MATCH=first['ETag'])
        self.assertEqual(again.status_code, 304)

    def test_big_phone_photo_is_shrunk_not_refused(self):
        import io
        from PIL import Image
        buffer = io.BytesIO()
        Image.new('RGB', (3000, 2000), 'red').save(buffer, 'JPEG')
        self.assertRedirects(self.upload('photo.jpg', buffer.getvalue(), 'image/jpeg'), reverse('user-card'))
        self.alice.profile.refresh_from_db()
        saved = Image.open(io.BytesIO(bytes(self.alice.profile.avatar_data)))
        self.assertLessEqual(max(saved.size), 400)

    def test_a_text_file_named_png_is_rejected(self):
        response = self.upload('fake.png', b'not an image')
        self.assertEqual(response.status_code, 200)
        self.alice.profile.refresh_from_db()
        self.assertFalse(self.alice.profile.has_avatar)

    def test_too_big_file_is_rejected(self):
        from unittest.mock import patch
        with patch('core.forms.MAX_AVATAR_BYTES', 10):
            response = self.upload('big.png', png_bytes())
        self.assertEqual(response.status_code, 200)
        self.alice.profile.refresh_from_db()
        self.assertFalse(self.alice.profile.has_avatar)

    def test_user_without_a_picture_gets_404(self):
        self.assertEqual(self.client.get(reverse('avatar')).status_code, 404)

    def test_everyone_only_sees_their_own_picture(self):
        self.upload('me.png', png_bytes())
        self.client.logout()
        self.client.login(username='bob', password='pass12345')
        self.assertEqual(self.client.get(reverse('avatar')).status_code, 404)

    def test_remove_deletes_the_picture(self):
        self.upload('me.png', png_bytes())
        page = self.client.get(reverse('user-card'))
        self.assertContains(page, 'name="remove"')
        self.assertRedirects(self.client.post(reverse('user-card'), {'remove': '1'}), reverse('user-card'))
        self.alice.profile.refresh_from_db()
        self.assertFalse(self.alice.profile.has_avatar)
        self.assertNotContains(self.client.get(reverse('user-card')), 'name="remove"')

    def test_guest_cannot_upload(self):
        self.client.logout()
        self.assertEqual(self.client.post(reverse('user-card'), {}).status_code, 302)

    def test_home_shows_my_summary_box(self):
        self.alice.email = 'alice@example.com'
        self.alice.save()
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'class="user-card"')
        self.assertContains(response, 'alice@example.com')


class AppointmentKindTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.client.login(username='alice', password='pass12345')
        self.url = reverse('appointment-create')

    def test_new_appointment_asks_for_the_kind_first(self):
        response = self.client.get(self.url)
        for kind in ('medical', 'general', 'reminder'):
            self.assertContains(response, f'?kind={kind}')

    def test_unknown_kind_shows_the_choices_again(self):
        response = self.client.get(self.url, {'kind': 'nonsense'})
        self.assertContains(response, '?kind=general')

    def test_medical_form_has_a_doctor_and_no_title(self):
        form = self.client.get(self.url, {'kind': 'medical'}).context['form']
        self.assertIn('doctor', form.fields)
        self.assertNotIn('doctor_name', form.fields)

    def test_general_form_has_a_title_and_an_optional_place(self):
        form = self.client.get(self.url, {'kind': 'general'}).context['form']
        self.assertIn('doctor_name', form.fields)
        self.assertNotIn('doctor', form.fields)
        self.assertFalse(form.fields['location'].required)

    def test_reminder_form_has_only_title_time_and_notes(self):
        form = self.client.get(self.url, {'kind': 'reminder'}).context['form']
        self.assertEqual(list(form.fields), ['doctor_name', 'appointment_time', 'notes'])

    def test_saving_a_general_appointment_keeps_its_kind_and_title(self):
        response = self.client.post(self.url + '?kind=general', {
            'doctor_name': 'Meeting with Ahmed', 'appointment_time': '2030-01-01T10:00'})
        self.assertRedirects(response, reverse('calendar'))
        saved = Appointment.objects.get(doctor_name='Meeting with Ahmed')
        self.assertEqual((saved.kind, saved.owner, saved.title), ('general', self.alice, 'Meeting with Ahmed'))

    def test_a_reminder_needs_a_title(self):
        response = self.client.post(self.url + '?kind=reminder', {'appointment_time': '2030-01-01T10:00'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Appointment.objects.filter(kind='reminder').exists())

    def test_existing_appointments_are_medical(self):
        self.assertEqual(self.appt.kind, 'medical')
        self.assertEqual(self.appt.title, 'Dr A')

    def test_editing_uses_the_kind_the_appointment_was_saved_with(self):
        note = Appointment.objects.create(
            owner=self.alice, kind='reminder', doctor_name='Call the bank',
            appointment_time=timezone.now() + timedelta(days=1))
        form = self.client.get(reverse('appointment-update', args=[note.pk])).context['form']
        self.assertEqual(list(form.fields), ['doctor_name', 'appointment_time', 'notes'])

    def test_calendar_shows_the_title_of_an_appointment_without_a_doctor(self):
        Appointment.objects.create(
            owner=self.alice, kind='general', doctor_name='Team meeting',
            appointment_time=timezone.now())
        response = self.client.get(reverse('calendar'))
        self.assertContains(response, 'Team meeting')
        self.assertContains(response, 'kind-general')


class LoginLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user('alice', password='pass12345')
        self.addCleanup(cache.clear)

    def log_in(self, password, url=None):
        return self.client.post(url or reverse('login'), {'username': 'alice', 'password': password})

    def test_locked_after_five_wrong_passwords(self):
        for _ in range(5):
            self.log_in('wrong')
        response = self.log_in('pass12345')
        self.assertContains(response, 'Too many wrong attempts')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_right_password_still_works_before_the_limit(self):
        for _ in range(4):
            self.log_in('wrong')
        self.assertEqual(self.log_in('pass12345').status_code, 302)

    def test_admin_login_is_limited_too(self):
        for _ in range(5):
            self.log_in('wrong', reverse('admin:login'))
        self.assertContains(self.log_in('pass12345', reverse('admin:login')), 'Too many wrong attempts')


class ChatbotColdStartTests(TestCase):
    def test_slow_client_start_does_not_eat_the_answer_time(self):
        def slow_client(api_key):
            sleep(0.3)

        with mock.patch.dict('os.environ', {'GEMINI_API_KEY': 'x'}), \
                mock.patch('core.chatbot.SLOW_AFTER_SECONDS', 0.2), \
                mock.patch('core.chatbot.get_client', side_effect=slow_client), \
                mock.patch('core.chatbot.ask_model', return_value='hello') as ask:
            self.assertEqual(chatbot.ask_gemini('hi'), 'hello')
        self.assertEqual(ask.call_count, 1)

    def test_two_first_questions_share_one_client(self):
        made = []

        def slow_make(**kwargs):
            sleep(0.1)
            made.append(mock.Mock())
            return made[-1]

        chatbot.make_client.cache_clear()
        self.addCleanup(chatbot.make_client.cache_clear)
        with mock.patch('google.genai.Client', side_effect=slow_make):
            answers = [chatbot.pool.submit(chatbot.get_client, 'x') for _ in range(4)]
            clients = {id(answer.result()) for answer in answers}
        self.assertEqual((len(made), len(clients)), (1, 1))


class DeleteAllMedicinesTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.other = Medicine.objects.create(
            owner=self.bob, name='Bob pill', dosage='1 mg', quantity=5,
            start_date=date.today(), first_dose_time=time(8, 0))
        self.url = reverse('medicine-delete-all')

    def test_needs_login(self):
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertEqual(Medicine.objects.count(), 2)

    def test_opening_the_page_deletes_nothing(self):
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(self.url), 'Panadol')
        self.assertTrue(Medicine.objects.filter(owner=self.alice).exists())

    def test_deletes_only_my_medicines(self):
        self.client.force_login(self.alice)
        self.assertRedirects(self.client.post(self.url), reverse('medicine-list'))
        self.assertEqual(list(Medicine.objects.all()), [self.other])
        self.assertFalse(DoseLog.objects.filter(pk=self.dose.pk).exists())


class VisitorButtonsTests(TestCase):
    def test_visitor_gets_log_in_first_and_sign_up(self):
        links = chatbot.split_links('Hello [[signup]]')[1]
        self.assertEqual([link['url'] for link in links], [reverse('login'), reverse('signup')])

    def test_logged_in_user_gets_neither(self):
        self.assertEqual(chatbot.split_links('Hello [[signup]]', logged_in=True)[1], [])

    def test_note_names_the_reply_language(self):
        self.assertIn('not in Arabic', chatbot.note_for('Sing me in', False))
        self.assertIn('Reply in Arabic', chatbot.note_for('شلون أضيف دوا', True))


class RulesTests(BaseCase):
    def test_pages_open_for_visitors_in_both_languages(self):
        for name in ('privacy', 'terms', 'cookies'):
            self.assertContains(self.client.get(reverse(name)), '29 December 2026')
            arabic = self.client.get(reverse(name), headers={'Accept-Language': 'ar'})
            self.assertContains(arabic, '29 ديسمبر 2026')

    def test_old_user_is_asked_once(self):
        self.client.login(username='alice', password='pass12345')
        self.assertContains(self.client.get('/'), 'consent_agree_data')
        self.client.post(reverse('agree'), {'agree_terms': 'on'})
        self.assertContains(self.client.get('/'), 'consent_agree_data')
        self.client.post(reverse('agree'), {'agree_terms': 'on', 'agree_data': 'on'})
        self.assertNotContains(self.client.get('/'), 'consent_agree_data')


APPLE = 'https://web.push.apple.com/abc'


class PushTests(BaseCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.client.login(username='alice', password='pass12345')

    def turn_on(self, endpoint=APPLE, **more):
        return self.client.post(reverse('push-on'), {
            'endpoint': endpoint, 'keys': {'p256dh': 'p', 'auth': 'a'}, **more}, content_type='application/json')

    def test_only_real_push_services_are_saved(self):
        for bad in ('http://web.push.apple.com/a', 'https://evil.com/a', 'https://127.0.0.1/a',
                    'https://web.push.apple.com.evil.com/a', 'https://evilpush.apple.com/a',
                    'https://web.push.apple.com:8000/a', 'https://x@fcm.googleapis.com/a',
                    'https://evil.com/?https://fcm.googleapis.com', 'https://[bad', 5):
            self.assertEqual(self.turn_on(bad).status_code, 400, bad)
        self.assertEqual(self.turn_on().json(), {'ok': True})
        self.assertEqual(self.turn_on('https://fcm.googleapis.com/fcm/send/x').json(), {'ok': True})
        self.assertEqual(self.alice.devices.count(), 2)

    def test_bad_body_and_visitors_are_refused(self):
        response = self.client.post(reverse('push-on'), 'nonsense', content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.client.logout()
        self.assertEqual(self.turn_on().status_code, 302)
        self.assertEqual(PushSubscription.objects.count(), 0)

    def test_other_user_cannot_turn_mine_off(self):
        self.turn_on()
        self.client.login(username='bob', password='pass12345')
        self.client.post(reverse('push-off'), {'endpoint': APPLE}, content_type='application/json')
        self.assertEqual(self.alice.devices.count(), 1)

    def test_timer_needs_the_secret(self):
        url = reverse('send-reminders')
        key = 'k' * 32
        self.assertEqual(self.client.post(url, headers={'X-Reminder-Key': ''}).status_code, 403)
        with mock.patch.dict('os.environ', REMINDER_KEY=key):
            self.assertEqual(self.client.post(url).status_code, 403)
            self.assertEqual(self.client.post(url, headers={'X-Reminder-Key': 'wrong'}).status_code, 403)
            self.assertEqual(self.client.get(url, headers={'X-Reminder-Key': key}).status_code, 405)
            self.assertEqual(self.client.post(url, headers={'X-Reminder-Key': key}).json(), {'ok': True, 'sent': 0})

    def test_due_things_are_sent_once_without_names(self):
        self.turn_on()
        now = timezone.now()
        DoseLog.objects.all().delete()
        for minutes, taken in ((5, False), (-10, False), (5, True), (30, False), (-90, False)):
            DoseLog.objects.create(medicine=self.med, taken=taken, scheduled_time=now + timedelta(minutes=minutes))
        Appointment.objects.filter(pk=self.appt.pk).update(appointment_time=now + timedelta(minutes=62))
        Appointment.objects.create(owner=self.alice, kind='reminder', doctor_name='Secret',
                                   appointment_time=now + timedelta(minutes=62))
        with mock.patch('core.push.send', return_value=True) as send:
            self.assertEqual(push.send_due(now), 2)
            self.assertEqual(push.send_due(now), 0)
        bodies = [call.args[1] for call in send.call_args_list]
        self.assertEqual(bodies[0].count(':'), 3)  # the label and two times
        self.assertIn('appointment', bodies[1])
        self.assertNotIn('Panadol', ' '.join(bodies))
        self.assertNotIn('Secret', ' '.join(bodies))

    def test_message_is_in_the_language_of_the_device(self):
        self.client.post(reverse('push-on'), {'endpoint': APPLE, 'keys': {'p256dh': 'p', 'auth': 'a'}},
                         content_type='application/json', headers={'Accept-Language': 'ar'})
        DoseLog.objects.update(scheduled_time=timezone.now())
        with mock.patch('core.push.send', return_value=True) as send:
            push.send_due()
        self.assertIn('دوائك', send.call_args.args[1])

    def test_other_users_are_not_reminded(self):
        PushSubscription.objects.create(user=self.bob, endpoint=APPLE, p256dh='p', auth='a')
        DoseLog.objects.update(scheduled_time=timezone.now())
        with mock.patch('core.push.send', return_value=True) as send:
            self.assertEqual(push.send_due(), 0)
        send.assert_not_called()

    def test_new_time_gives_a_new_reminder(self):
        Appointment.objects.filter(pk=self.appt.pk).update(reminded=True)
        self.client.post(reverse('appointment-update', args=[self.appt.pk]), {
            'doctor': self.doctor.pk, 'appointment_time': '2030-01-01T10:00', 'location': 'Clinic'})
        self.appt.refresh_from_db()
        self.assertFalse(self.appt.reminded)

    def test_real_encryption_opens_on_the_device_and_dead_devices_go_away(self):
        import base64

        import http_ece
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        def text(raw):
            return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()

        phone = ec.generate_private_key(ec.SECP256R1())
        public = phone.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        device = PushSubscription.objects.create(
            user=self.alice, endpoint=APPLE, p256dh=text(public), auth=text(b'1' * 16))
        answer = mock.Mock(status_code=201, reason='', text='')
        with mock.patch('requests.post', return_value=answer) as post:
            self.assertTrue(push.send(device, 'hello', 'calendar'))
        sent = post.call_args.kwargs
        opened = json.loads(http_ece.decrypt(sent['data'], private_key=phone, auth_secret=b'1' * 16))
        self.assertEqual(opened, {'title': 'MED-Reminder', 'body': 'hello', 'url': '/calendar/'})
        self.assertIn('k=' + push.public_key(), {k.lower(): v for k, v in sent['headers'].items()}['authorization'])
        answer.status_code = 410
        with mock.patch('requests.post', return_value=answer):
            self.assertFalse(push.send(device, 'hello'))
        self.assertEqual(PushSubscription.objects.count(), 0)

    def test_box_is_offered_next_to_the_medicines(self):
        for url in (reverse('medicine-list'), '/'):
            self.assertContains(self.client.get(url), 'data-key="' + push.public_key())
        self.client.login(username='bob', password='pass12345')
        self.assertNotContains(self.client.get(reverse('medicine-list')), 'id="reminders"')

    def test_worker_and_manifest(self):
        worker = self.client.get('/sw.js')
        self.assertEqual(worker['Content-Type'], 'text/javascript')
        self.assertEqual(self.client.get('/manifest.webmanifest').json()['display'], 'standalone')


@mock.patch.dict('os.environ', GOOGLE_CLIENT_ID='id', GOOGLE_CLIENT_SECRET='secret')
class GoogleTests(BaseCase):
    def come_back(self, email='new@example.com', sub='1', state=None, verified=True, nonce=None):
        start = self.client.post(reverse('google-start'))
        self.assertTrue(start['Location'].startswith('https://accounts.google.com/'))
        saved = self.client.session['google']
        claims = {'sub': sub, 'email': email, 'email_verified': verified, 'nonce': nonce or saved['nonce']}
        with mock.patch('core.google_login.exchange', return_value=claims):
            return self.client.get(reverse('google-callback'), {'code': 'c', 'state': state or saved['state']})

    def user_id(self):
        return self.client.session.get('_auth_user_id')

    def test_new_person_makes_an_account(self):
        self.assertRedirects(self.come_back(), reverse('google-signup'))
        self.client.post(reverse('google-signup'), {'username': 'newbie'})
        self.assertFalse(User.objects.filter(username='newbie').exists())
        self.client.post(reverse('google-signup'), {'username': 'newbie', 'agree_terms': 'on', 'agree_data': 'on'})
        user = User.objects.get(username='newbie')
        self.assertEqual((user.email, user.google.sub, user.has_usable_password()), ('new@example.com', '1', False))
        self.assertEqual(self.user_id(), str(user.pk))
        self.client.logout()
        self.assertRedirects(self.come_back(email='changed@example.com'), '/')
        self.assertEqual(self.user_id(), str(user.pk))
        self.client.post(reverse('google-disconnect'))
        self.assertTrue(GoogleAccount.objects.exists())  # no password yet, so it stays
        self.assertNotContains(self.client.get(reverse('password-change')), 'old_password')
        self.client.post(reverse('delete-account'), {'confirm': 'DELETE'})
        self.assertFalse(User.objects.filter(username='newbie').exists())

    def test_same_email_never_opens_the_old_account(self):
        User.objects.filter(pk=self.alice.pk).update(email='New@example.com')
        self.assertRedirects(self.come_back(), reverse('login'))
        self.assertIsNone(self.user_id())
        self.client.login(username='alice', password='pass12345')
        self.assertRedirects(self.come_back(), reverse('settings'))
        self.assertEqual(self.alice.google.sub, '1')
        self.client.logout()
        self.come_back()
        self.assertEqual(self.user_id(), str(self.alice.pk))

    def test_fake_answers_are_refused(self):
        GoogleAccount.objects.create(user=self.alice, sub='1')
        for wrong in ({'state': 'x'}, {'nonce': 'x'}, {'verified': False}):
            self.assertRedirects(self.come_back(**wrong), reverse('login'))
            self.assertIsNone(self.user_id())
        response = self.client.get(reverse('google-callback'), {'code': 'c', 'state': 'x'})
        self.assertRedirects(response, reverse('login'))

    def test_one_google_account_opens_one_account(self):
        GoogleAccount.objects.create(user=self.bob, sub='1')
        self.client.login(username='alice', password='pass12345')
        self.come_back()
        self.assertFalse(GoogleAccount.objects.filter(user=self.alice).exists())

    def test_blocked_user_stays_out(self):
        GoogleAccount.objects.create(user=self.alice, sub='1')
        User.objects.filter(pk=self.alice.pk).update(is_active=False)
        self.come_back()
        self.assertIsNone(self.user_id())

    def test_hidden_without_keys(self):
        self.assertContains(self.client.get(reverse('login')), reverse('google-start'))
        with mock.patch.dict('os.environ', GOOGLE_CLIENT_ID=''):
            self.assertNotContains(self.client.get(reverse('login')), reverse('google-start'))
            self.assertEqual(self.client.post(reverse('google-start')).status_code, 404)
