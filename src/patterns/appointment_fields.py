from collections.abc import Mapping
from datetime import date, datetime

FIELDS = {
    'date': 'appointment_date',
    'status': 'status',
    'doctor': 'doctor_name',
    'specialty': 'specialty',
    'type': 'appointment_type',
}


def get_field(item, name):
    key = FIELDS[name]
    if isinstance(item, Mapping):
        return item.get(key)
    return getattr(item, key, None)


def to_datetime(value):
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    return datetime.fromisoformat(str(value).strip())


def to_date(value):
    parsed = to_datetime(value)
    return parsed.date() if parsed else None


def format_when(value):
    parsed = to_datetime(value)
    if parsed is None:
        return ''
    if parsed.hour == 0 and parsed.minute == 0:
        return parsed.strftime('%Y-%m-%d')
    return parsed.strftime('%Y-%m-%d %H:%M')
