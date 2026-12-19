
from models.follow_up import FollowUp


def main():
    sent_count = FollowUp.send_due_reminders()
    print(f"Follow-up reminders sent: {sent_count}")


if __name__ == "__main__":
    main()