# Doctor-Appointment-Patient-Portal-

## Member 4 – Phase 4
This contribution implements FR-9, FR-13 and FR-14. See `docs/Phase4_Member4_Report.md` for MVC mapping, behavior, and verification notes. Routes: `GET/POST /appointments/my` (GET) and `POST /appointments/<id>/cancel`; `GET/POST /medical-history/mine`; `GET /medical-history/patient/<patient_id>` for authorized doctors. Existing app blueprint auto-discovery, session roles, global CSRF protection and SQL Server schema are reused.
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
6. Set the Program/script to the full path of your Python executable.
7. Set Add arguments to:
   `src\send_follow_up_reminders.py`
8. Set Start in to the project root directory.
9. Save the task and use **Run** to test it.

### Deployment note

Windows Task Scheduler is a local scheduling option. In production, configure an appropriate scheduler or cron job to execute the script daily.

The reminder process is separate from the Flask web server and must be scheduled explicitly.
