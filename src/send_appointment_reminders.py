from models.notification_service import NotificationService


def main():
    sent_count = NotificationService.send_upcoming_appointment_reminders()
    print(f"Appointment reminders sent: {sent_count}")


if __name__ == "__main__":
    main()