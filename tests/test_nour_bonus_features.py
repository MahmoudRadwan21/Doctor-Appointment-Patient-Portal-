import re
from datetime import date, datetime

import pytest

from src.patterns.appointment_filter_strategy import (
    AppointmentSearch,
    CompositeFilter,
    DateFilter,
    DateRangeFilter,
    NoFilter,
    StatusFilter,
    build_strategy,
)
from src.patterns.appointment_pdf_exporter import (
    AppointmentPdfExporter,
    PdfDocumentAdapter,
    RawPdfEngine,
)


def make(day, status, doctor='Dr. Salma', specialty='Cardiology', kind='Consultation'):
    return {
        'appointment_date': day,
        'status': status,
        'doctor_name': doctor,
        'specialty': specialty,
        'appointment_type': kind,
    }


@pytest.fixture
def appointments():
    return [
        make('2026-12-01', 'Completed'),
        make('2026-12-10 09:30:00', 'Cancelled'),
        make(datetime(2026, 12, 20, 14, 0), 'Scheduled'),
        make(date(2026, 12, 25), 'Scheduled'),
        make('2027-01-05', 'No-Show'),
    ]


def test_status_filter_is_case_insensitive(appointments):
    result = StatusFilter('scheduled').apply(appointments)
    assert len(result) == 2
    assert all(item['status'] == 'Scheduled' for item in result)


def test_status_filter_all_or_empty_returns_everything(appointments):
    assert len(StatusFilter('all').apply(appointments)) == 5
    assert len(StatusFilter('').apply(appointments)) == 5
    assert len(StatusFilter(None).apply(appointments)) == 5


def test_date_filter_matches_strings_datetimes_and_dates(appointments):
    assert len(DateFilter('2026-12-10').apply(appointments)) == 1
    assert len(DateFilter(date(2026, 12, 20)).apply(appointments)) == 1
    assert len(DateFilter('2026-12-25').apply(appointments)) == 1
    assert DateFilter('2026-12-02').apply(appointments) == []


def test_date_range_filter_is_inclusive(appointments):
    result = DateRangeFilter('2026-12-10', '2026-12-25').apply(appointments)
    assert len(result) == 3


def test_date_range_filter_supports_open_ended_ranges(appointments):
    assert len(DateRangeFilter(start='2026-12-20').apply(appointments)) == 3
    assert len(DateRangeFilter(end='2026-12-10').apply(appointments)) == 2
    assert len(DateRangeFilter().apply(appointments)) == 5


def test_date_range_filter_rejects_reversed_range():
    with pytest.raises(ValueError):
        DateRangeFilter('2026-12-25', '2026-12-01')


def test_composite_filter_combines_strategies(appointments):
    strategy = CompositeFilter(StatusFilter('Scheduled'), DateRangeFilter(end='2026-12-20'))
    result = strategy.apply(appointments)
    assert len(result) == 1


def test_search_context_swaps_strategy_at_runtime(appointments):
    search = AppointmentSearch()
    assert len(search.search(appointments)) == 5
    search.set_strategy(StatusFilter('Completed'))
    assert len(search.search(appointments)) == 1
    search.set_strategy(None)
    assert len(search.search(appointments)) == 5


def test_build_strategy_chooses_the_right_filters(appointments):
    assert isinstance(build_strategy(), NoFilter)
    assert isinstance(build_strategy(status='Cancelled'), StatusFilter)
    assert isinstance(build_strategy(start='2026-12-01'), DateRangeFilter)
    combined = build_strategy(status='Scheduled', start='2026-12-21')
    assert isinstance(combined, CompositeFilter)
    assert len(combined.apply(appointments)) == 1


def test_filters_do_not_modify_the_input_list(appointments):
    snapshot = list(appointments)
    StatusFilter('Completed').apply(appointments)
    assert appointments == snapshot


def test_pdf_export_returns_a_well_formed_document(appointments):
    data = AppointmentPdfExporter().export('Sara Ali', appointments, today=date(2026, 12, 15))
    assert data.startswith(b'%PDF-1.4')
    assert data.rstrip().endswith(b'%%EOF')
    start = int(re.search(rb'startxref\n(\d+)', data).group(1))
    assert data[start:start + 4] == b'xref'
    assert b'Sara Ali' in data
    assert b'Dr. Salma' in data
    assert b'Upcoming appointments' in data
    assert b'Previous appointments' in data


def test_pdf_export_with_no_appointments_still_works():
    data = AppointmentPdfExporter().export('Sara Ali', [], today=date(2026, 12, 15))
    assert data.startswith(b'%PDF')
    assert data.count(b'No appointments.') == 2


def test_pdf_export_escapes_special_characters():
    rows = [make('2026-12-20', 'Scheduled', doctor='Dr. (Ali) \\ Hassan')]
    data = AppointmentPdfExporter().export('Sara', rows, today=date(2026, 12, 15))
    assert b'Dr. \\(Ali\\) \\\\ Hassan' in data


def test_pdf_export_adds_pages_for_long_histories():
    rows = [make(f'2026-11-{(index % 28) + 1:02d}', 'Completed') for index in range(120)]
    data = AppointmentPdfExporter().export('Sara', rows, today=date(2026, 12, 15))
    assert data.count(b'/Type /Page ') >= 2


def test_exporter_accepts_a_custom_writer_factory(appointments):
    class Recorder:
        def __init__(self):
            self.rows = []

        def title(self, text):
            self.rows.append(text)

        def line(self, text, bold=False):
            self.rows.append(text)

        def gap(self):
            pass

        def table_row(self, cells, widths, bold=False):
            self.rows.append(tuple(cells))

        def render(self):
            return self.rows

    rows = AppointmentPdfExporter(writer_factory=Recorder).export(
        'Sara', appointments, today=date(2026, 12, 15))
    assert 'Appointment History' in rows
    assert 'Total appointments: 5' in rows


def test_adapter_truncates_long_cells():
    engine = RawPdfEngine()
    writer = PdfDocumentAdapter(engine)
    writer.table_row(['x' * 80], [50])
    assert b'...' in writer.render()
