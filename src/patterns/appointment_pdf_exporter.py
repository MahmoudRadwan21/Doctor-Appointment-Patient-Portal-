from abc import ABC, abstractmethod
from datetime import date, datetime

from src.patterns.appointment_fields import format_when, get_field, to_date


class RawPdfEngine:
    PAGE_WIDTH = 595
    PAGE_HEIGHT = 842

    def __init__(self):
        self._pages = [[]]

    def new_page(self):
        self._pages.append([])

    def draw_text(self, x, y, size, text, bold=False):
        font = 'F2' if bold else 'F1'
        safe = text.encode('latin-1', 'replace').decode('latin-1')
        safe = safe.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        self._pages[-1].append(f'BT /{font} {size} Tf {x} {y} Td ({safe}) Tj ET')

    def build(self):
        out = bytearray(b'%PDF-1.4\n')
        offsets = {}

        def add(number, body):
            offsets[number] = len(out)
            out.extend(f'{number} 0 obj\n'.encode('latin-1'))
            out.extend(body)
            out.extend(b'\nendobj\n')

        first_page_id = 5
        page_ids = [first_page_id + 2 * index for index in range(len(self._pages))]
        kids = ' '.join(f'{page_id} 0 R' for page_id in page_ids)

        add(1, b'<< /Type /Catalog /Pages 2 0 R >>')
        add(2, f'<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>'.encode('latin-1'))
        add(3, b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>')
        add(4, b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>')

        for page_id, operations in zip(page_ids, self._pages):
            content = '\n'.join(operations).encode('latin-1')
            page = (
                f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.PAGE_WIDTH} {self.PAGE_HEIGHT}] '
                f'/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {page_id + 1} 0 R >>'
            )
            add(page_id, page.encode('latin-1'))
            add(page_id + 1, f'<< /Length {len(content)} >>\nstream\n'.encode('latin-1') + content + b'\nendstream')

        total = max(offsets) + 1
        xref_position = len(out)
        out.extend(f'xref\n0 {total}\n'.encode('latin-1'))
        out.extend(b'0000000000 65535 f \n')
        for number in range(1, total):
            out.extend(f'{offsets[number]:010d} 00000 n \n'.encode('latin-1'))
        out.extend(f'trailer\n<< /Size {total} /Root 1 0 R >>\nstartxref\n{xref_position}\n%%EOF'.encode('latin-1'))
        return bytes(out)


class DocumentWriter(ABC):
    @abstractmethod
    def title(self, text):
        raise NotImplementedError

    @abstractmethod
    def line(self, text, bold=False):
        raise NotImplementedError

    @abstractmethod
    def gap(self):
        raise NotImplementedError

    @abstractmethod
    def table_row(self, cells, widths, bold=False):
        raise NotImplementedError

    @abstractmethod
    def render(self):
        raise NotImplementedError


class PdfDocumentAdapter(DocumentWriter):
    LEFT = 50
    TOP = 800
    BOTTOM = 50
    CHAR_WIDTH = 5.6

    def __init__(self, engine=None):
        self._engine = engine or RawPdfEngine()
        self._y = self.TOP

    def _reserve(self, height):
        if self._y - height < self.BOTTOM:
            self._engine.new_page()
            self._y = self.TOP
        self._y -= height

    def title(self, text):
        self._reserve(28)
        self._engine.draw_text(self.LEFT, self._y, 16, text, bold=True)

    def line(self, text, bold=False):
        self._reserve(16)
        self._engine.draw_text(self.LEFT, self._y, 10, text, bold=bold)

    def gap(self):
        self._reserve(10)

    def table_row(self, cells, widths, bold=False):
        self._reserve(16)
        x = self.LEFT
        for cell, width in zip(cells, widths):
            limit = max(int(width / self.CHAR_WIDTH), 4)
            text = str(cell or '')
            if len(text) > limit:
                text = text[:limit - 3] + '...'
            self._engine.draw_text(x, self._y, 10, text, bold=bold)
            x += width

    def render(self):
        return self._engine.build()


class AppointmentPdfExporter:
    COLUMNS = (('Date', 100), ('Doctor', 125), ('Specialty', 110), ('Type', 90), ('Status', 70))

    def __init__(self, writer_factory=PdfDocumentAdapter):
        self._writer_factory = writer_factory

    def export(self, patient_name, appointments, today=None, generated_at=None):
        today = today or date.today()
        generated_at = generated_at or datetime.now()
        headers = [name for name, _ in self.COLUMNS]
        widths = [width for _, width in self.COLUMNS]
        upcoming, previous = self._split(appointments, today)

        writer = self._writer_factory()
        writer.title('Appointment History')
        writer.line(f'Patient: {patient_name}')
        writer.line(f'Generated: {generated_at.strftime("%Y-%m-%d %H:%M")}')
        writer.line(f'Total appointments: {len(upcoming) + len(previous)}')
        writer.gap()
        self._section(writer, 'Upcoming appointments', upcoming, headers, widths)
        writer.gap()
        self._section(writer, 'Previous appointments', previous, headers, widths)
        return writer.render()

    def _split(self, appointments, today):
        upcoming, previous = [], []
        for item in appointments:
            day = to_date(get_field(item, 'date'))
            if day is not None and day >= today:
                upcoming.append(item)
            else:
                previous.append(item)
        upcoming.sort(key=lambda item: to_date(get_field(item, 'date')))
        previous.sort(key=lambda item: to_date(get_field(item, 'date')) or date.min, reverse=True)
        return upcoming, previous

    def _section(self, writer, heading, items, headers, widths):
        writer.line(heading, bold=True)
        if not items:
            writer.line('No appointments.')
            return
        writer.table_row(headers, widths, bold=True)
        for item in items:
            writer.table_row(
                [
                    format_when(get_field(item, 'date')),
                    get_field(item, 'doctor'),
                    get_field(item, 'specialty'),
                    get_field(item, 'type'),
                    get_field(item, 'status'),
                ],
                widths,
            )
