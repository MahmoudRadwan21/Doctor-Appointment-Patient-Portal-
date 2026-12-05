from models import db   # member 1's helper: db.query(sql, params) / db.execute(sql, params)


class Specialty:
    @staticmethod
    def list_all(lang="en"):
        """All specialties; the name is in Arabic when lang == 'ar' (FR-6, NFR-5)."""
        col = "name_ar" if lang == "ar" else "name_en"   # fixed whitelist, not user input
        return db.query(
            f"SELECT specialty_id, {col} AS name FROM specialties ORDER BY {col}"
        )

    @staticmethod
    def exists(specialty_id):
        return bool(db.query(
            "SELECT 1 AS ok FROM specialties WHERE specialty_id = ?", (specialty_id,)
        ))
