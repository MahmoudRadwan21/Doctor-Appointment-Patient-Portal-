import os
import uuid

from models import db

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


class ProfilePictureError(Exception):
    pass


class ProfilePicture:
    @staticmethod
    def validate_file(filename, file_bytes):
        if not filename or "." not in filename:
            raise ProfilePictureError("Invalid file name. Please upload a PNG, JPG, or WEBP image.")
        ext = filename.rsplit(".", 1)[1].strip().lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ProfilePictureError("Unsupported file type. Allowed: PNG, JPG, JPEG, WEBP.")
        if not file_bytes:
            raise ProfilePictureError("Uploaded file is empty.")
        if len(file_bytes) > MAX_FILE_SIZE_BYTES:
            raise ProfilePictureError("File size exceeds the 2 MB limit.")
        return ext

    @staticmethod
    def save_picture(user_id, filename, file_bytes, upload_dir):
        ext = ProfilePicture.validate_file(filename, file_bytes)
        os.makedirs(upload_dir, exist_ok=True)
        safe_name = f"user_{int(user_id)}_{uuid.uuid4().hex}.{ext}"
        full_path = os.path.join(upload_dir, safe_name)
        with open(full_path, "wb") as f:
            f.write(file_bytes)

        relative_path = f"uploads/profile_pictures/{safe_name}"
        db.execute(
            "UPDATE users SET profile_picture = ? WHERE user_id = ?",
            (relative_path, user_id),
        )
        return relative_path

    @staticmethod
    def get_picture(user_id):
        rows = db.query(
            "SELECT profile_picture FROM users WHERE user_id = ?",
            (user_id,),
        )
        if not rows:
            return None
        return rows[0].profile_picture

    @staticmethod
    def remove_picture(user_id, static_root=None):
        current = ProfilePicture.get_picture(user_id)
        db.execute(
            "UPDATE users SET profile_picture = NULL WHERE user_id = ?",
            (user_id,),
        )
        if current and static_root:
            full_path = os.path.join(static_root, current)
            if os.path.isfile(full_path):
                os.remove(full_path)