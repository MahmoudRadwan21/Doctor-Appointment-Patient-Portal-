\# Doctor Appointment \& Patient Portal



CSAI 203 Introduction to Software Engineering, Fall 2026.



\## Team Members



\- Mahmoud Radwan

\- Yousef Elsalamony

\- Jana Ezz

\- Nour Hassan



\## Description



A web application for a clinic. Patients register, search for doctors, book and cancel appointments and keep their medical history. Doctors manage their schedule and view the history of their patients. Receptionists manage appointments, and the admin creates staff accounts.



The interface is available in English and Arabic.



Built with Python, Flask, Jinja2, SQL Server and pyodbc, following the MVC pattern.



\## Features



\- Patient registration, login and logout

\- Doctor search by specialty and doctor profile with available time slots

\- Appointment booking and cancellation

\- Medical history for patients, viewable by doctors

\- Doctor schedule management (add and view time slots)

\- Admin dashboard and staff account creation

\- English and Arabic interface



\## Project Structure



\- `src/` application code (`models/`, `controllers/`, `templates/`, `static/`, `utils/`)

\- `tests/` automated tests

\- `deployment/` database scripts (`schema.sql`, `seed.sql`)

\- `docs/` project documents



\## Setup (Windows)



Requirements: Python 3.11, SQL Server, SQL Server Management Studio and ODBC Driver 18 for SQL Server.



1\. Clone the repository and open a Command Prompt in its folder.



2\. Open `deployment/schema.sql` in SQL Server Management Studio and run it. It creates the `ClinicDB` database.



3\. Open `deployment/seed.sql` in SQL Server Management Studio and run it. It adds specialties, demo accounts, doctors and time slots for the next 7 days. It is safe to run twice.



4\. Create the settings file:



&#x20;  ```

&#x20;  copy .env.example .env

&#x20;  ```



5\. Edit `.env`: inside the `DB\_CONNECTION` line, change `SERVER=localhost` if your server has another name, and set `SECRET\_KEY` to a long random value.



6\. Create the environment and install the packages:



&#x20;  ```

&#x20;  python -m venv venv

&#x20;  venv\\Scripts\\activate

&#x20;  pip install -r requirements.txt

&#x20;  ```



7\. Run the application:



&#x20;  ```

&#x20;  python src\\app.py

&#x20;  ```



8\. Open http://127.0.0.1:5000



\## Demo Accounts



These accounts are created by `seed.sql` for testing only.



| Role | Email | Password |

|------|-------|----------|

| Admin | admin@clinic.com | Admin@123 |

| Receptionist | recep@clinic.com | Recep@123 |

| Doctor | ahmed@clinic.com (also mona, karim, laila, omar, heba) | Doctor@123 |

| Patient | patient1@clinic.com | Patient@123 |



Registration creates patient accounts. Staff accounts are created by the admin.



The seeded time slots start from the day after you run `seed.sql` and cover 7 days. Use the date field on a doctor's profile page to move between days. If the slots have run out, a doctor can add new ones from the schedule page.



\## Tests



The tests need the database from step 2.



```

pytest -q

```



\## Documents



\- \[Software Requirements Specification](docs/SRS.pdf)

\- \[Software Design Document](docs/Design.pdf)

\- \[Cancellation and medical history notes](docs/Phase4\_Member4\_Report.md)

