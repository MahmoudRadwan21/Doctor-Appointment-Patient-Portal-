from models import db

_RATING_SQL = """
    (SELECT AVG(CAST(r.score AS FLOAT))
       FROM ratings r
       JOIN appointments a ON a.appointment_id = r.appointment_id
       JOIN slots sl       ON sl.slot_id = a.slot_id
      WHERE sl.doctor_id = d.user_id)
"""


class Doctor:
    @staticmethod
    def search_by_specialty(specialty_id):
        """FR-6: doctors of one specialty, with average rating (None = no ratings)."""
        return db.query(f"""
            SELECT d.user_id AS doctor_id, u.full_name, d.bio,
                   s.name_en, s.name_ar,
                   {_RATING_SQL} AS avg_rating
              FROM doctors d
              JOIN users u       ON u.user_id = d.user_id
              JOIN specialties s ON s.specialty_id = d.specialty_id
             WHERE d.specialty_id = ?
             ORDER BY u.full_name
        """, (specialty_id,))

    @staticmethod
    def find_by_id(doctor_id):
        """FR-7: one doctor or None."""
        rows = db.query(f"""
            SELECT d.user_id AS doctor_id, u.full_name, d.bio,
                   s.name_en, s.name_ar,
                   {_RATING_SQL} AS avg_rating
              FROM doctors d
              JOIN users u       ON u.user_id = d.user_id
              JOIN specialties s ON s.specialty_id = d.specialty_id
             WHERE d.user_id = ?
        """, (doctor_id,))
        return rows[0] if rows else None

    @staticmethod
    def get_average_rating(doctor_id):
        d = Doctor.find_by_id(doctor_id)
        return round(d["avg_rating"], 1) if d and d["avg_rating"] is not None else None


    @staticmethod
    def list_all():
        """FR-12: active doctors, for the receptionist's filter."""
        return db.query("""
            SELECT d.user_id AS doctor_id, u.full_name
              FROM doctors d
              JOIN users u ON u.user_id = d.user_id
             WHERE u.is_active = 1
             ORDER BY u.full_name
        """)


    @staticmethod
    def search(specialty_id=None, name=None, min_rating=None, sort_by="name"):
        """FR-24: search active doctors by specialty, name, and minimum average rating."""
        sql = (
            "SELECT * FROM ("
            f"  SELECT d.user_id AS doctor_id, u.full_name, d.bio,"
            f"         s.name_en, s.name_ar,"
            f"         {_RATING_SQL} AS avg_rating,"
            f"         d.specialty_id"
            "    FROM doctors d"
            "    JOIN users u       ON u.user_id = d.user_id"
            "    JOIN specialties s ON s.specialty_id = d.specialty_id"
            "   WHERE u.is_active = 1"
            ") AS doc_results WHERE 1 = 1"
        )
        params = []
        if specialty_id:
            sql += " AND specialty_id = ?"
            params.append(int(specialty_id))
        if name and name.strip():
            sql += " AND full_name LIKE ?"
            params.append(f"%{name.strip()}%")
        if min_rating is not None:
            sql += " AND avg_rating IS NOT NULL AND avg_rating >= ?"
            params.append(float(min_rating))
        if sort_by == "rating":
            sql += " ORDER BY CASE WHEN avg_rating IS NULL THEN 1 ELSE 0 END, avg_rating DESC, full_name ASC"
        else:
            sql += " ORDER BY full_name ASC"
        return db.query(sql, tuple(params))
