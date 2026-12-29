![MedReminder logo](docs/logo.png)

# MedReminder

**Live site:** https://medreminder-ljem.onrender.com (the first visit can take about a minute while the free server wakes up)

MedReminder is a Django web app for keeping track of your medicines. Each user has a private list of medicines, sees today's doses and marks them as taken, and keeps their doctors and appointments in one place. A chatbot answers questions about using the app.

## Features

**Account**
- Sign up with a username, email and password (the birth date is optional). Log in, log out, and reset a forgotten password by email.
- A profile page (click your name at the top right) with your picture, name, email, age, dose history, settings, language and log out.
- Profile picture upload (PNG, JPG, WebP or GIF, up to 15 MB). Big photos are shrunk to 400 px and saved in the database, so they work on the live site too.
- Settings: change your username, email or password, download your data, or delete your account.

**Medicines and doses**
- Add, view, edit and delete your own medicines (full CRUD). Each has a unit (tablet, capsule, ml, drops, spoon, puff or injection), and doses can be decimals, such as 1.5 per dose (at least 1).
- Auto schedule: the app creates every dose from the amount you have. Manual schedule: you add each dose yourself.
- The Medicines page starts with today's doses and an "I took it" button. Taking a dose lowers the stock once, even if you click twice.
- A "Buy more soon" badge shows when less than 3 days of supply are left.
- Dose history shows which past doses were taken and which were not marked as taken.
- Search your medicines, doctors and dose history by name.

**Doctors and appointments**
- Add, edit and delete your doctors and appointments (full CRUD).
- Three kinds of appointment: medical (you pick a doctor from your list), general (a title and an optional place) and reminder (a title and a time).
- The admin can add shared doctors in `/admin/` by leaving the owner empty. Every user can pick them but not change them.
- The Calendar page shows today's appointments, a month view with previous and next buttons, and your upcoming appointments.

**Home page**
- A summary box with your picture, name, email and age, the doses you have left today, your next appointment and a tip of the day.
- Pill Flight, a one-minute browser game for when you are bored. It works with a finger, a mouse or the arrow keys, and needs no download. The best score stays on your device.

**Reminders**
- Phone and browser notifications (Web Push) for doses, and an hour before an appointment. They never show the medicine name. Turn them on in Settings. On iPhone, add the site to the Home Screen first.
- A free Google Apps Script timer (`docs/reminders_timer.gs`) calls the site every 10 minutes with a secret header.

**Privacy**
- Privacy, terms and cookies pages in English and Arabic, and two separate agreements at sign up.
- Optional login with Google. It asks for the email only.

**Everywhere**
- Works on PC and phone. On small screens the menu opens as a side panel.
- English and Arabic, with right-to-left layout in Arabic. The language choice is remembered.
- Light and dark mode. The first visit follows your device setting, and the choice is remembered.
- Users aged 60 and over get a larger interface, 25% bigger, after they log in (based on the birth date).
- A chatbot on every page, powered by Google Gemini (needs `GEMINI_API_KEY`). It only helps with using the app and never gives medical advice. Each visitor can send 30 messages a minute.
- Every page except the home page, the game, log in, sign up, password reset and the chatbot needs a login, and users only see their own data (other users get a 404).
- Automated tests cover ownership, schedules, taking doses, profiles, sign up, password reset, pictures, doctors, appointments, the chatbot, search, languages and the home page. Run them with `python manage.py test`.

## How the schedule works

Each medicine has a `schedule_mode`.

- **Auto:** days = quantity ÷ (dose_amount × times_per_day). When the medicine is saved, the app creates one `DoseLog` for every dose, starting at `start_date` and `first_dose_time`.
- **Manual:** the app creates nothing. You add each dose yourself from the medicine's page.

Marking a dose as taken lowers the stock by `dose_amount`, once. If the medicine is edited, only future doses that are not taken are rebuilt.

## Tech stack

- Python 3 and Django, with Django's translation system for English and Arabic (`locale/ar`)
- SQLite on your own computer, PostgreSQL on the live site
- HTML and CSS (rem units, responsive, CSS variables for the light and dark themes, no framework)
- Plain JavaScript and `<canvas>` for the game, no libraries
- `python-dotenv` for settings kept out of the code

### Libraries (`requirements.txt`)

| Library | Why it is used |
| --- | --- |
| `Django` | The web framework |
| `Pillow` | Profile picture uploads |
| `python-dotenv` | Reads settings from `.env` |
| `google-genai` | The chatbot (Google Gemini) |
| `asgiref`, `sqlparse`, `tzdata` | Required by Django |
| `gunicorn` | Runs the app on the live server |
| `whitenoise` | Serves CSS and images on the live server |
| `psycopg2-binary` | Connects Django to PostgreSQL |
| `dj-database-url` | Reads the database address from `DATABASE_URL` |
| `pywebpush`, `cryptography` | Encrypt and send the notifications |
| `google-auth`, `requests` | Check the answer from Google login |

## ERD

![ERD](docs/erd.png)

| Model | Purpose |
| --- | --- |
| `User` | Django's built-in user, used for authentication |
| `Medicine` | A medicine owned by a user, with its stock and schedule mode (full CRUD) |
| `DoseLog` | One scheduled dose of a medicine, marked taken or not |
| `Doctor` | A doctor owned by a user, with specialty and contact info (full CRUD) |
| `Appointment` | A medical visit, general appointment or reminder owned by a user; a medical one can be linked to a `Doctor` (full CRUD) |
| `PushSubscription` | One device that asked for notifications |
| `GoogleAccount` | One-to-one with `User`; the Google id that opens the account |
| `Profile` | One-to-one with `User`; stores the birth date (used for the larger interface for ages 60 and over) and the profile picture (a small JPEG) |

Relationships: one `User` has one `Profile`, many `Medicine`, many `Doctor` and many `Appointment`. One `Medicine` has many `DoseLog`. One `Doctor` has many `Appointment`. A doctor with no owner is shared by every user.

## User stories

1. As a new visitor, I want to sign up with a username, email, password and birth date, so that I have a private account.
2. As a user, I want to log in and log out, so that only I can reach my data.
3. As a user, I want to add a medicine with its dosage, quantity and times per day, so that the app knows what I take and how much I have.
4. As a user, I want the app to build my dose schedule from the quantity I have, so that I do not enter every dose myself.
5. As a user, I want to add my own dose times manually, so that I can follow a routine the app cannot guess.
6. As a user, I want to view, edit and delete my medicines, so that my list and stock stay correct.
7. As a user, I want to see today's doses and mark each as taken, so that I know what to take and my stock goes down.
8. As a user, I want a warning when a medicine is about to run out, so that I can refill it in time.
9. As a user, I want to see which past doses I marked as taken, so that I can check my history.
10. As a user, I want to add, edit and delete medical visits, general appointments and reminders, so that I do not forget them.
11. As a user, I want to see my next appointment and a calendar of all my appointments, so that I know what is coming up.
12. As a user, I want to see short tips on the first page, so that I feel supported when I am unwell.
13. As a user, I want to use the site in Arabic or English, so that I understand everything.
14. As a user, I want to see only my own data, and to be sent to the login page if I am not logged in, so that my health information stays private.
15. As a user, I want the site to work on my PC and on my phone, so that I can use it anywhere.
16. As a user, I want to save my doctors and pick one when I add an appointment, so that I do not retype their name.
17. As an older user, I want a larger interface, so that I can read it easily.
18. As a user, I want to ask a chatbot how to use the app, so that I get quick help.
19. As a user, I want the chatbot to answer in my language and never give medical advice, so that I can trust it.
20. As a user, I want a dark mode, so that the site is easy on my eyes at night.

## Getting started

```bash
git clone https://github.com/YHM9205/MED-REMANDER.git
cd MED-REMANDER
python -m venv venv
source venv/bin/activate        # Windows (Git Bash): source venv/Scripts/activate
pip install -r requirements.txt   # includes Pillow, needed for profile pictures
```

Create a `.env` file next to `manage.py`:

```
SECRET_KEY=put-a-long-random-string-here
DEBUG=True
GEMINI_API_KEY=your-key-from-google-ai-studio   # optional, only for the chatbot
```

You can generate a key with:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

Then:

```bash
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000.

In development, password reset emails are printed in the terminal where `runserver` is running. To send real emails, set `EMAIL_BACKEND` and your mail server settings in `.env`.

## Running the tests

```bash
python manage.py test
```

## Deployment

The steps below use Render. Any host that runs Python and PostgreSQL works the same way. SQLite files are wiped on most free hosts when the app restarts, so use PostgreSQL on the live site.

1. Push the project to GitHub. Make sure `.env` and `db.sqlite3` are not in the repository.
2. On Render, create a PostgreSQL database and copy its internal database URL.
3. Create a new Web Service from the GitHub repository.
4. Build command:

   ```bash
   pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
   ```

5. Start command:

   ```bash
   gunicorn config.wsgi --threads 8
   ```

6. Add these environment variables to the Web Service:

   | Variable | Value |
   | --- | --- |
   | `SECRET_KEY` | A new long random key (see Getting started) |
   | `DEBUG` | `False` |
   | `ALLOWED_HOSTS` | Your site's domain, for example `medreminder.onrender.com` |
   | `CSRF_TRUSTED_ORIGINS` | `https://` followed by the same domain |
   | `DATABASE_URL` | The PostgreSQL URL from step 2 |
   | `SECURE_HTTPS` | `True` |
   | `GEMINI_API_KEY` | Your Gemini key (optional, only for the chatbot) |
   | `NEON_DATABASE_URL` | A Neon address (optional). It replaces `DATABASE_URL`; on the first deploy everything is copied over |
   | `REMINDER_KEY` | A long random value, the same one as in the Apps Script timer (for reminders) |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | From Google Cloud (optional, only for Google login) |
   | `CONTACT_EMAIL` | The email shown on the privacy page (optional) |

7. Optional: create the admin account. Render's free plan has no shell, so let the build do it. Add these three variables to the Web Service:

   | Variable | Value |
   | --- | --- |
   | `DJANGO_SUPERUSER_USERNAME` | A name nobody has signed up with yet (not `admin`) |
   | `DJANGO_SUPERUSER_EMAIL` | Your email |
   | `DJANGO_SUPERUSER_PASSWORD` | A long, hard password |

   Then change the build command to:

   ```bash
   pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate && (python manage.py createsuperuser --noinput || true)
   ```

   After the deploy, log in at `/admin/`. If the username is already taken, the build prints "That username is already taken" and carries on, so pick a new name. Once you can log in, delete `DJANGO_SUPERUSER_PASSWORD` from Render.

Profile pictures are saved in the database (shrunk to a small JPEG), so they survive restarts and deploys on the free host.

On Render's free plan, the site sleeps after 15 minutes without visitors and takes about a minute to wake up, and a free database expires after 30 days.

## Security notes

- Secrets live in `.env`, which is git-ignored.
- Views filter by `owner=request.user`, so another user's object returns 404.
- "I took it" and the chatbot only accept POST requests and are protected by CSRF.
- Uploaded pictures are checked to be real images, re-encoded as small JPEGs (this also removes anything hidden inside the file), and only their owner can see them.
- Forms check dose amounts against the stock and reject extreme numbers and dates.
- `DEBUG` is off unless `DEBUG=True` is set in `.env`.
- With `SECURE_HTTPS=True`, the site redirects to HTTPS and uses secure session and CSRF cookies.
- The chatbot writes replies with `textContent`, not `innerHTML`, and the Gemini key is read from the environment and never sent to the browser.

## Future features

- Chatbot answers that use the user's own data
- A phone app
- PDF reports to share with a doctor
- Family accounts
- More languages besides English and Arabic
- Medical reports

## Author

Yousif ([@YHM9205](https://github.com/YHM9205))
