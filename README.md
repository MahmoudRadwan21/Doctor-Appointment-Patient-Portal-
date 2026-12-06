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
## Project Structure
## Project Structure

```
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

   ```
   copy .env.example .env
   ```

5. Edit `.env`: inside the `DB_CONNECTION` line, change `SERVER=localhost` if your server has another name, and set `SECRET_KEY` to a long random value.

6. Create the environment and install the packages:

   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

7. Run the application:

   ```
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

```
pytest -q
```

## Documents

- [Software Requirements Specification](docs/SRS.pdf)
- [Software Design Document](docs/Design.pdf)
- [Cancellation and medical history notes](docs/Phase4_Member4_Report.md)
