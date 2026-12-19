# Doctor Appointment & Patient Portal

CSAI 203 Introduction to Software Engineering, Fall 2026.

## Team Members

- Mahmoud Radwan
- Yousef Elsalamony
- Jana Ezz
- Nour Hassan

## Description

A web application for a clinic. Patients register, search for doctors, book and cancel appointments, manage follow-ups, and keep their medical history. Doctors manage their schedule and view the history of their patients. Receptionists manage appointments and online consultation links, and the admin creates and manages staff accounts.

The interface supports instant switching between English (LTR) and Arabic (RTL).

Built with Python, Flask, Jinja2, SQL Server and pyodbc, following the MVC pattern.

## Features

- Patient registration, login, logout, password reset (single-use expiring tokens), and forced temporary-password change
- Role-based access control (patient, doctor, receptionist, admin) with progressive login lockout and CSRF protection
- Doctor search by specialty and doctor profile with available time slots
- Appointment booking, rescheduling, cancellation, online consultation requests, and follow-ups
- Versioned medical history for patients, viewable by their doctors
- Doctor schedule management (add, block, and release time slots)
- In-app notifications and reminder jobs
- Admin dashboard and staff account management
- Bilingual English / Arabic interface (EN/AR toggle with RTL layout and database persistence)

## Project Structure

```
.
??? .github/workflows/ CI pipeline (SQL Server, pytest, Docker build)
??? src/
?   ??? models/        data access and business logic
?   ??? controllers/   Flask blueprints (routes)
?   ??? templates/     Jinja2 pages
?   ??? static/        CSS and JavaScript
?   ??? utils/         CSRF, role checks, translations
?   ??? app.py         Flask application factory
?   ??? wsgi.py        Gunicorn production entry point
??? tests/             automated unit, integration, security & performance tests
??? deployment/        schema.sql, seed.sql
??? docs/              SRS, design, security & performance reports
??? Dockerfile         containerized production build (Gunicorn + ODBC Driver 18)
??? requirements.txt
??? .env.example
```

## Setup (Windows)

Requirements: Python 3.11+, SQL Server, SQL Server Management Studio and ODBC Driver 18 for SQL Server.

1. Clone the repository and open a terminal in its folder.
2. Run `deployment/schema.sql` then `deployment/seed.sql` in SQL Server Management Studio.
3. Copy `.env.example` to `.env` and set `DB_CONNECTION` and `SECRET_KEY`.
4. Create a virtual environment and install dependencies:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

5. Run the application:

```
python src\app.py
```

6. Open http://127.0.0.1:5000

## Running with Docker

```bash
docker build -t doctor-portal .
docker run --rm -p 5000:5000 \
  -e SECRET_KEY="replace-with-strong-random-secret" \
  -e SESSION_COOKIE_SECURE=false \
  -e DB_CONNECTION="DRIVER={ODBC Driver 18 for SQL Server};SERVER=host.docker.internal,1433;DATABASE=ClinicDB;UID=sa;PWD=<PASSWORD>;Encrypt=yes;TrustServerCertificate=yes" \
  doctor-portal
```

## Demo Accounts

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@clinic.com | Admin@123 |
| Receptionist | recep@clinic.com | Recep@123 |
| Doctor | ahmed@clinic.com (also mona, karim, laila, omar, heba) | Doctor@123 |
| Patient | patient1@clinic.com | Patient@123 |

## Tests & CI

```
pytest -v
```

GitHub Actions (`.github/workflows/ci.yml`) provisions SQL Server 2022, loads `schema.sql` and `seed.sql`, runs `pytest -v`, and builds/verifies the Docker image on every push and pull request.

## Documents

- [Software Requirements Specification](docs/SRS.pdf)
- [Software Design Document](docs/Design.pdf)
- [NFR-1 Performance Report](docs/NFR1_Performance_Report.md)
- [NFR-2 Security Verification Report](docs/NFR2_Security_Report.md)
- [Cancellation and Medical History Notes](docs/Phase4_Member4_Report.md)
