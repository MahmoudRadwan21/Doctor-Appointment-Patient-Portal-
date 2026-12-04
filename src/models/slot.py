from datetime import date, datetime, timedelta

from models import db

SLOT_LENGTH = timedelta(minutes=30)


def generate(doctor_id, day, start, end):
    if day < date.today():
        raise ValueError("Date cannot be in the past")
    if end <= start:
        raise ValueError("End time must be after start time")
    if start.minute not in (0, 30) or end.minute not in (0, 30):
        raise ValueError("Times must be on the hour or half hour")

    current = datetime.combine(day, start)
    last = datetime.combine(day, end)
    created = skipped = 0

    conn = db.get_connection()
    try:
        cursor = conn.cursor()
        while current < last:
            cursor.execute(
                "SELECT 1 FROM slots WHERE doctor_id = ? AND start_time = ?",
                (doctor_id, current))
            if cursor.fetchone():
                skipped += 1
            else:
                cursor.execute(
                    "INSERT INTO slots (doctor_id, start_time, end_time) "
                    "VALUES (?, ?, ?)",
                    (doctor_id, current, current + SLOT_LENGTH))
                created += 1
            current += SLOT_LENGTH
        conn.commit()
        return created, skipped
    finally:
        conn.close()


def find_available(doctor_id, day):
    # returns all slots of the day with their status
    first = datetime.combine(day, datetime.min.time())
    return db.query(
        "SELECT slot_id, start_time, end_time, status FROM slots "
        "WHERE doctor_id = ? AND start_time >= ? AND start_time < ? "
        "ORDER BY start_time",
        (doctor_id, first, first + timedelta(days=1)))


def _change_status(slot_id, doctor_id, old, new):
    conn = db.get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE slots SET status = ? "
            "WHERE slot_id = ? AND doctor_id = ? AND status = ?",
            (new, slot_id, doctor_id, old))
        changed = cursor.rowcount == 1
        conn.commit()
        return changed
    finally:
        conn.close()


def block(slot_id, doctor_id):
    return _change_status(slot_id, doctor_id, "Available", "Blocked")


def release(slot_id, doctor_id):
    # unblock a blocked slot
    return _change_status(slot_id, doctor_id, "Blocked", "Available")