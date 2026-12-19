from fpdf import FPDF


class AppointmentPDFExporter:
    """Generates a PDF report of a patient's previous and upcoming appointments (FR-25)."""

    @staticmethod
    def _get_field(appt, key, default="-"):
        if isinstance(appt, dict):
            return str(appt.get(key, default) or default)
        return str(getattr(appt, key, default) or default)

    def export(self, appointments, patient_name="Patient"):
        """Return PDF bytes for the given list of appointments."""
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)

        # Header
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, "Appointment History Report", ln=True, align="C")
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(0, 8, f"Patient: {patient_name}", ln=True, align="C")
        pdf.ln(6)

        # Table Header
        headers = [("Date", 32), ("Doctor", 45), ("Specialty", 42), ("Type", 36), ("Status", 35)]
        pdf.set_font("Helvetica", "B", 10)
        for title, width in headers:
            pdf.cell(width, 8, title, border=1, align="C")
        pdf.ln()

        # Table Rows
        pdf.set_font("Helvetica", "", 9)
        if not appointments:
            pdf.cell(190, 10, "No appointments found.", border=1, align="C", ln=True)
        else:
            for appt in appointments:
                date_val = self._get_field(appt, "appointment_date", self._get_field(appt, "date"))[:16]
                doctor_val = self._get_field(appt, "doctor_name")[:22]
                spec_val = self._get_field(appt, "specialty")[:20]
                type_val = self._get_field(appt, "appointment_type", "Consultation")[:18]
                status_val = self._get_field(appt, "status")[:15]

                pdf.cell(32, 8, date_val, border=1)
                pdf.cell(45, 8, doctor_val, border=1)
                pdf.cell(42, 8, spec_val, border=1)
                pdf.cell(36, 8, type_val, border=1)
                pdf.cell(35, 8, status_val, border=1, ln=True)

        return bytes(pdf.output())
