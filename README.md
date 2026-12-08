![MedReminder logo](docs/logo.png)

# MedReminder

A Django web app where each user keeps a list of their medicines, sees today's doses, marks them as taken, and tracks their doctor appointments.

Built for General Assembly, Project 4.

## Screenshots

<!-- TODO: add 3 screenshots after the pages are styled: medicine list, today's doses, appointments -->

## Features

- Sign up, log in, log out
- Add, view, edit and delete your own medicines (full CRUD)
- Auto schedule: the app builds the dose schedule from the quantity you have
- Today's doses page with a "Taken" button; the stock goes down once per dose
- Low-stock warning in the medicine list
- Dose history showing taken and missed doses
- Add, view, edit and delete your doctor appointments (full CRUD)
- Every page requires login, and users only see their own data (other users get a 404)
- Responsive layout for PC and phone
- First page with doses left today, your next appointment and a tip of the day
- Automated tests for ownership, scheduling, taking doses and the first page

### Coming next

- Manual schedule: add your own doses
- Arabic and English, with right-to-left support

## How the schedule works

Each medicine has a `schedule_mode`.

- **Auto:** days = quantity ÷ (dose_amount × times_per_day). When the medicine is saved, the app creates one `DoseLog` for every dose, starting at `start_date` and `first_dose_time`.
- **Manual:** planned, the user will add each dose by hand.

Marking a dose as taken lowers the stock by `dose_amount`, once. If the medicine is edited, only future doses that are not taken are rebuilt.

## Tech stack

- Python 3 and Django (with Django's translation system for languages)
- SQLite
- HTML and CSS (rem units, responsive, no framework)
- `python-dotenv` for settings kept out of the code

## ERD

![ERD](docs/erd.png)

| Model | Purpose |
| --- | --- |
| `User` | Django's built-in user, used for authentication |
| `Medicine` | A medicine owned by a user, with its stock and schedule mode (full CRUD) |
| `DoseLog` | One scheduled dose of a medicine, marked taken or not |
| `Appointment` | A doctor visit owned by a user (full CRUD) |

Relationships: one `User` has many `Medicine` and many `Appointment`; one `Medicine` has many `DoseLog`.

## User stories

1. As a new visitor, I want to sign up with a username and password, so that I have a private account.
2. As a user, I want to log in and log out, so that only I can reach my data.
3. As a user, I want to add a medicine with its dosage, quantity and times per day, so that the app knows what I take and how much I have.
4. As a user, I want the app to build my dose schedule from the quantity I have, so that I do not enter every dose myself.
5. As a user, I want to add my own dose times manually, so that I can follow a routine the app cannot guess.
6. As a user, I want to view, edit and delete my medicines, so that my list and stock stay correct.
7. As a user, I want to see today's doses and mark each as taken, so that I know what to take and my stock goes down.
8. As a user, I want a warning when a medicine is about to run out, so that I can refill it in time.
9. As a user, I want to see my past doses marked as taken or missed, so that I can check my history.
10. As a user, I want to add, edit and delete appointments with the doctor's name, time and place, so that I do not forget them.
11. As a user, I want to see my next appointment and my full schedule, so that I know what is coming up.
12. As a user, I want to see short tips on the first page, so that I feel supported when I am unwell.
13. As a user, I want to use the site in Arabic or English, so that I understand everything.
14. As a user, I want to see only my own data, and to be sent to the login page if I am not logged in, so that my health information stays private.
15. As a user, I want the site to work on my PC and on my phone, so that I can use it anywhere.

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
- "Taken" only accepts POST requests and is protected by CSRF.
- Forms validate dose amounts against the stock.

## Future features

- A scripted chatbot that knows its user (local, no API)
- Email or Telegram reminders
- Android app
- PDF export for the doctor
- Family accounts
- Weekly adherence chart
- More languages

## Author

Yousif ([@YHM9205](https://github.com/YHM9205))
