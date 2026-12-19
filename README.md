
# Doctor Appointment & Patient Portal

CSAI 203 Introduction to Software Engineering, Fall 2026.

## Team Members

- Mahmoud Radwan
- Yousef Elsalamony
- Jana Ezz
- Nour Hassan

## Description

A web application for a clinic. Patients register, search for doctors, book and cancel appointments and keep their medical history. Doctors manage their schedule and view the history of their patients. Receptionists manage appointments, and the admin creates staff accounts.

The interface is available in English and Arabic.

Built with Python, Flask, Jinja2, SQL Server and pyodbc, following the MVC pattern.

## Features

- Patient registration, login and logout
- Doctor search by specialty and doctor profile with available time slots
- Appointment booking and cancellation
- Medical history for patients, viewable by doctors
- Doctor schedule management (add and view time slots)
- Admin dashboard and staff account creation
- English and Arabic interface
- Online consultations and notifications
- Follow-up scheduling, progress reports and doctor reviews
- Appointment status management

## Member 4 – Phase 4

This contribution implements FR-9, FR-13 and FR-14. See `docs/Phase4_Member4_Report.md` for MVC mapping, behavior, and verification notes.

Routes include:
- `GET/POST /appointments/my`
- `POST /appointments/<id>/cancel`
- `GET/POST /medical-history/mine`
- `GET /medical-history/patient/<patient_id>` for authorized doctors.

Existing app blueprint auto-discovery, session roles, global CSRF protection and SQL Server schema are reused.

## Follow-up Reminder Automation

The project includes a reminder script that sends notifications to patients who have pending follow-ups due today or earlier.

### Manual execution

Run the following command from the project root:

```bash
python src/send_follow_up_reminders.py
```

The script prints the number of reminders sent.

### Automatic execution on Windows

The script can be scheduled using Windows Task Scheduler.

1. Open **Task Scheduler**.
2. Select **Create Basic Task**.
3. Set the task name to `Clinic Follow Up Reminders`.
4. Choose **Daily** and configure the preferred execution time (for example, 9:00 AM).
5. Select **Start a program**.
6. Set Program/script to the full path of your Python executable.
7. Set Add arguments to `src\send_follow_up_reminders.py`.
8. Set Start in to the project root directory.
9. Save the task and use **Run** to test it.

### Deployment note

Windows Task Scheduler is a local scheduling option. In production, configure an appropriate scheduler or cron job to execute the script daily.

The reminder process is separate from the Flask web server and must be scheduled explicitly.

## Project Structure

```text
.
├── src/
│   ├── models/        data access and business logic
│   ├── controllers/   Flask blueprints (routes)
│   ├── templates/     Jinja2 pages
│   ├── static/        CSS and JavaScript
│   └── utils/         CSRF, role checks, translations
├── tests/             automated tests
├── deployment/        schema.sql, seed.sql
├── docs/              SRS, design and phase reports
├── requirements.txt
└── .env.example
```

## Setup (Windows)

Requirements: Python 3.11, SQL Server, SQL Server Management Studio and ODBC Driver 18 for SQL Server.

1. Clone the repository and open a Command Prompt in its folder.
2. Open `deployment/schema.sql` in SQL Server Management Studio and run it. It creates the `ClinicDB` database.
3. Open `deployment/seed.sql` in SQL Server Management Studio and run it. It adds specialties, demo accounts, doctors and time slots for the next 7 days. It is safe to run twice.
4. Create the settings file:

   ```cmd
   copy .env.example .env
   ```

5. Edit `.env`: inside the `DB_CONNECTION` line, change `SERVER=localhost` if your server has another name, and set `SECRET_KEY` to a long random value.
6. Create the environment and install the packages:

   ```cmd
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

7. Run the application:

   ```cmd
   python src\app.py
   ```

8. Open http://127.0.0.1:5000

## Demo Accounts

These accounts are created by `seed.sql` for testing only.

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@clinic.com | Admin@123 |
| Receptionist | recep@clinic.com | Recep@123 |
| Doctor | ahmed@clinic.com (also mona, karim, laila, omar, heba) | Doctor@123 |
| Patient | patient1@clinic.com | Patient@123 |

Registration creates patient accounts. Staff accounts are created by the admin.

The seeded time slots start from the day after you run `seed.sql` and cover 7 days. Use the date field on a doctor's profile page to move between days. If the slots have run out, a doctor can add new ones from the schedule page.

## Tests

The tests need the database from step 2.

```bash
pytest -q
```

## Documents

- [Software Requirements Specification](docs/SRS.pdf)
- [Software Design Document](docs/Design.pdf)
- [Cancellation and medical history notes](docs/Phase4_Member4_Report.md)
