![MedReminder logo](docs/logo.png)

# MedReminder

A Django web app where each user keeps a list of their medicines, sees today's doses, marks them as taken, and tracks their doctors and appointments. A small chatbot answers common questions about the app.

## Features

- Sign up (with birth date), log in and log out to keep every user's info protected
- Add, view, edit and delete your own medicines, doctors and appointments (full CRUD)
- Each medicine has a unit (tablet, capsule, ml, drops, spoon, puff or injection) and accepts decimal amounts, for example 1.5 per dose (a dose must be at least 1)
- Appointments are linked to one of your doctors; the doctor list only shows your own doctors
- Appointments calendar: a month view showing your appointments on their day, with previous and next month links
- Auto schedule: the app builds the dose schedule from the quantity you have
- Today's doses page with a "Taken" button; the stock goes down once per dose
- A "Refill soon" badge in the medicine list when less than 3 days of supply are left
- Dose history showing taken and missed doses
- Medicines, doses, history, appointments, calendar and doctors require login, and users only see their own data (other users get a 404). The home page, login, sign up and the chatbot are open to everyone
- Responsive layout for PC and phone
- English and Arabic, with right-to-left layout in Arabic; a button in the menu switches the language and the choice is remembered
- Light and dark mode: a button in the menu switches it, the choice is remembered, and the first visit follows the device setting
- Age-based experience: users aged 60 and over get a larger interface (set from the birth date in the profile)
- Floating chatbot on every page: answers come from the `BotAnswer` table, managed in the admin (only approved answers, each for guests, users or everyone), using keyword and close-match search
- First page with doses left today, your next appointment and a tip of the day
- Automated tests for ownership, scheduling, taking doses, profiles and age, sign up, doctors, the chatbot and the first page

### Coming next

- Manual schedule: add your own doses

## How the schedule works

Each medicine has a `schedule_mode`.

- **Auto:** days = quantity ÷ (dose_amount × times_per_day). When the medicine is saved, the app creates one `DoseLog` for every dose, starting at `start_date` and `first_dose_time`.
- **Manual:** planned, the user will add each dose by hand.

Marking a dose as taken lowers the stock by `dose_amount`, once. If the medicine is edited, only future doses that are not taken are rebuilt.

## Tech stack

- Python 3 and Django, with Django's translation system for English and Arabic (`locale/ar`)
- SQLite
- HTML and CSS (rem units, responsive, CSS variables for the light and dark themes, no framework)
- `python-dotenv` for settings kept out of the code

## ERD

![ERD](docs/erd.png)

| Model | Purpose |
| --- | --- |
| `User` | Django's built-in user, used for authentication |
| `Medicine` | A medicine owned by a user, with its stock and schedule mode (full CRUD) |
| `DoseLog` | One scheduled dose of a medicine, marked taken or not |
| `Doctor` | A doctor owned by a user, with specialty and contact info (full CRUD) |
| `Appointment` | A doctor visit owned by a user, linked to a `Doctor` (full CRUD) |
| `Profile` | One-to-one with `User`; stores the birth date used for the age-based experience |
| `BotAnswer` | A chatbot answer with keywords, audience (guest, user or all) and an approved flag |

Relationships: one `User` has one `Profile`, many `Medicine`, many `Doctor` and many `Appointment`; one `Medicine` has many `DoseLog`; one `Doctor` has many `Appointment`.

## User stories

1. As a new visitor, I want to sign up with a username and password, so that I have a private account.
2. As a user, I want to log in and log out, so that only I can reach my data.
3. As a user, I want to add a medicine with its dosage, quantity and times per day, so that the app knows what I take and how much I have.
4. As a user, I want the app to build my dose schedule from the quantity I have, so that I do not enter every dose myself.
5. (Planned) As a user, I want to add my own dose times manually, so that I can follow a routine the app cannot guess.
6. As a user, I want to view, edit and delete my medicines, so that my list and stock stay correct.
7. As a user, I want to see today's doses and mark each as taken, so that I know what to take and my stock goes down.
8. As a user, I want a warning when a medicine is about to run out, so that I can refill it in time.
9. As a user, I want to see my past doses marked as taken or missed, so that I can check my history.
10. As a user, I want to add, edit and delete appointments with the doctor's name, time and place, so that I do not forget them.
11. As a user, I want to see my next appointment and a calendar of all my appointments, so that I know what is coming up.
12. As a user, I want to see short tips on the first page, so that I feel supported when I am unwell.
13. As a user, I want to use the site in Arabic or English, so that I understand everything.
14. As a user, I want to see only my own data, and to be sent to the login page if I am not logged in, so that my health information stays private.
15. As a user, I want the site to work on my PC and on my phone, so that I can use it anywhere.
16. As a user, I want to save my doctors and pick one when I add an appointment, so that I do not retype their name.
17. As an older user, I want a larger interface, so that I can read it easily.
18. As a user, I want to ask a chatbot how to use the app, so that I get quick help.
19. As an admin, I want to write and approve the chatbot answers in the admin site, so that I control what it says.
20. As a user, I want a dark mode, so that the site is easy on my eyes at night.

## Getting started

```bash
git clone https://github.com/YHM9205/MED-REMANDER.git
cd MED-REMANDER
python -m venv venv
source venv/bin/activate        # Windows (Git Bash): source venv/Scripts/activate
pip install -r requirements.txt
```

Create a `.env` file next to `manage.py`:

```
SECRET_KEY=put-a-long-random-string-here
DEBUG=True
```

You can generate a key with:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

Then:

```bash
python manage.py migrate
python manage.py seed_bot          # optional: adds the default chatbot answers
python manage.py createsuperuser   # optional, for /admin/
python manage.py runserver
```

Open http://127.0.0.1:8000.

## Running the tests

```bash
python manage.py test
```

## Security notes

- Secrets live in `.env`, which is git-ignored.
- Views filter by `owner=request.user`, so another user's object returns 404.
- "Taken" and the chatbot only accept POST requests and are protected by CSRF.
- Forms validate dose amounts against the stock.
- `DEBUG` is off unless `DEBUG=True` is set in `.env`.
- The chatbot writes replies with `textContent`, not `innerHTML`, and only shows answers marked as approved.

## Future features

- Chatbot answers that use the user's own data (local, no API)
- Email or Telegram reminders
- phone app
- PDF export reports to the doctor
- Family accounts
- More languages besides English and Arabic

## Author

Yousif ([@YHM9205](https://github.com/YHM9205))
