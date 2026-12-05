# Doctor Appointment \& Patient Portal

CSAI 203 Introduction to Software Engineering, Fall 2026.

## Team Members

* Mahmoud Radwan
* Yousef Elsalamony
* Jana Ezz
* Nour Hassan

## Description

A web application for a clinic. Patients register, book and cancel appointments and keep their medical history. Doctors manage their schedule and view the history of their patients.

Built with Python, Flask, Jinja2, SQL Server and pyodbc, following the MVC pattern.

## Project Structure

* `src/` application code (`models/`, `controllers/`, `templates/`, `static/`, `utils/`)
* `tests/` automated tests
* `deployment/` database script
* `docs/` project documents

## Setup (Windows)

Requirements: Python 3.11, SQL Server, SQL Server Management Studio and ODBC Driver 18 for SQL Server.

1. Clone the repository and open a Command Prompt in its folder.
2. Open `deployment/schema.sql` in SQL Server Management Studio and run it. It creates the `ClinicDB` database.
3. Create the settings file: `copy .env.example .env`
4. Edit `.env`: change `SERVER=` if your server is not `localhost`, and set `SECRET\_KEY` to a long random value.
5. Create the environment and install the packages:

&#x20;python -m venv venv
        venv\\Scripts\\activate
        pip install -r requirements.txt


6. Run the application: `python src\\app.py`
7. Open http://127.0.0.1:5000

Registration creates patient accounts.

## Tests

The tests need the database from step 2.

&#x20;   pytest -q


## Documents

* [Software Requirements Specification](docs/SRS.pdf)
* [Software Design Document](docs/Design.pdf)
* [Cancellation and medical history notes](docs/Phase4_Member4_Report.md)

