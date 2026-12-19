import os
from types import SimpleNamespace
import pytest

from models import db
from models.profile_picture import MAX_FILE_SIZE_BYTES, ProfilePicture, ProfilePictureError


def test_validate_file_accepts_valid_image():
    ext = ProfilePicture.validate_file("avatar.JPG", b"fake-image-bytes")
    assert ext == "jpg"


@pytest.mark.parametrize("bad_name", ["", "noext", "virus.exe", "doc.pdf", "script.svg"])
def test_validate_file_rejects_invalid_extension(bad_name):
    with pytest.raises(ProfilePictureError):
        ProfilePicture.validate_file(bad_name, b"data")


def test_validate_file_rejects_empty_file():
    with pytest.raises(ProfilePictureError):
        ProfilePicture.validate_file("photo.png", b"")


def test_validate_file_rejects_oversized_file():
    oversized = b"x" * (MAX_FILE_SIZE_BYTES + 1)
    with pytest.raises(ProfilePictureError):
        ProfilePicture.validate_file("photo.png", oversized)


def test_save_picture_writes_file_and_updates_db(monkeypatch, tmp_path):
    executed = []
    monkeypatch.setattr(db, "execute", lambda sql, params=(): executed.append((sql, params)))

    rel_path = ProfilePicture.save_picture(
        user_id=7,
        filename="me.png",
        file_bytes=b"\x89PNG\r\n",
        upload_dir=str(tmp_path),
    )

    assert rel_path.startswith("uploads/profile_pictures/user_7_")
    assert rel_path.endswith(".png")
    saved_filename = os.path.basename(rel_path)
    assert (tmp_path / saved_filename).read_bytes() == b"\x89PNG\r\n"
    assert len(executed) == 1
    assert "UPDATE users SET profile_picture = ?" in executed[0][0]
    assert executed[0][1] == (rel_path, 7)


def test_get_picture_returns_path_or_none(monkeypatch):
    monkeypatch.setattr(
        db, "query", lambda sql, params=(): [SimpleNamespace(profile_picture="uploads/profile_pictures/a.png")]
    )
    assert ProfilePicture.get_picture(7) == "uploads/profile_pictures/a.png"

    monkeypatch.setattr(db, "query", lambda sql, params=(): [])
    assert ProfilePicture.get_picture(7) is None


def test_remove_picture_clears_db_and_deletes_file(monkeypatch, tmp_path):
    uploads = tmp_path / "uploads" / "profile_pictures"
    uploads.mkdir(parents=True)
    img_file = uploads / "user_7_old.png"
    img_file.write_bytes(b"img")

    monkeypatch.setattr(
        db, "query", lambda sql, params=(): [SimpleNamespace(profile_picture="uploads/profile_pictures/user_7_old.png")]
    )
    executed = []
    monkeypatch.setattr(db, "execute", lambda sql, params=(): executed.append((sql, params)))

    ProfilePicture.remove_picture(7, static_root=str(tmp_path))

    assert not img_file.exists()
    assert len(executed) == 1
    assert "SET profile_picture = NULL" in executed[0][0]