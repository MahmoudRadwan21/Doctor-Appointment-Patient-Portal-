from abc import ABC, abstractmethod

from src.patterns.appointment_fields import get_field, to_date


class FilterStrategy(ABC):
    @abstractmethod
    def apply(self, appointments):
        raise NotImplementedError


class NoFilter(FilterStrategy):
    def apply(self, appointments):
        return list(appointments)


class StatusFilter(FilterStrategy):
    def __init__(self, status):
        self._status = (status or '').strip().lower()

    def apply(self, appointments):
        if self._status in ('', 'all'):
            return list(appointments)
        return [
            item for item in appointments
            if str(get_field(item, 'status') or '').strip().lower() == self._status
        ]


class DateFilter(FilterStrategy):
    def __init__(self, day):
        self._day = to_date(day)

    def apply(self, appointments):
        if self._day is None:
            return list(appointments)
        return [item for item in appointments if to_date(get_field(item, 'date')) == self._day]


class DateRangeFilter(FilterStrategy):
    def __init__(self, start=None, end=None):
        self._start = to_date(start)
        self._end = to_date(end)
        if self._start and self._end and self._start > self._end:
            raise ValueError('start date must not be after end date')

    def apply(self, appointments):
        if self._start is None and self._end is None:
            return list(appointments)
        result = []
        for item in appointments:
            day = to_date(get_field(item, 'date'))
            if day is None:
                continue
            if self._start and day < self._start:
                continue
            if self._end and day > self._end:
                continue
            result.append(item)
        return result


class CompositeFilter(FilterStrategy):
    def __init__(self, *strategies):
        self._strategies = strategies

    def apply(self, appointments):
        result = list(appointments)
        for strategy in self._strategies:
            result = strategy.apply(result)
        return result


class AppointmentSearch:
    def __init__(self, strategy=None):
        self._strategy = strategy or NoFilter()

    def set_strategy(self, strategy):
        self._strategy = strategy or NoFilter()

    def search(self, appointments):
        return self._strategy.apply(appointments)


def build_strategy(status=None, date_value=None, start=None, end=None):
    parts = []
    if status:
        parts.append(StatusFilter(status))
    if date_value:
        parts.append(DateFilter(date_value))
    if start or end:
        parts.append(DateRangeFilter(start, end))
    if not parts:
        return NoFilter()
    if len(parts) == 1:
        return parts[0]
    return CompositeFilter(*parts)
