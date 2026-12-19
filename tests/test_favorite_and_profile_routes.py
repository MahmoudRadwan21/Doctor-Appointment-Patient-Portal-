import io
from unittest.mock import patch

from models.favorite_doctor import FavoriteDoctorError
from models.profile_picture import ProfilePictureError


def _login(client, user_id=10, role="patient"):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["role"] = role
        sess["lang"] = "en"
        sess["full_name"] = "Test Patient"
        sess["must_change_password"] = False


# --- FR-21: Favorite doctors routes ---

def test_favorites_list_renders(client):
    _login(client)
    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.list_favorites",
        return_value=[],
    ) as mock_list:
        resp = client.get("/favorites")
    assert resp.status_code == 200
    mock_list.assert_called_once_with(10)


def test_favorites_add_paths(client):
    _login(client)

    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.add_favorite",
        return_value=True,
    ) as mock_add:
        resp = client.post("/favorites/add/3")
    assert resp.status_code == 302
    assert "/favorites" in resp.headers["Location"]
    mock_add.assert_called_once_with(10, 3)

    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.add_favorite",
        return_value=False,
    ):
        resp = client.post("/favorites/add/3")
    assert resp.status_code == 302
    assert "/favorites" in resp.headers["Location"]

    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.add_favorite",
        side_effect=LookupError,
    ):
        resp = client.post("/favorites/add/999")
    assert resp.status_code == 404

    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.add_favorite",
        side_effect=FavoriteDoctorError("Cannot favorite doctor."),
    ):
        resp = client.post("/favorites/add/3")
    assert resp.status_code == 302
    assert "/favorites" in resp.headers["Location"]


def test_favorites_remove_paths(client):
    _login(client)

    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.remove_favorite",
    ) as mock_rm:
        resp = client.post("/favorites/remove/3")
    assert resp.status_code == 302
    assert "/favorites" in resp.headers["Location"]
    mock_rm.assert_called_once_with(10, 3)

    with patch(
        "controllers.patient.favorite_controller.FavoriteDoctor.remove_favorite",
        side_effect=FavoriteDoctorError("Not in favorites."),
    ):
        resp = client.post("/favorites/remove/3")
    assert resp.status_code == 302
    assert "/favorites" in resp.headers["Location"]


# --- FR-22: Profile picture routes ---

def test_profile_picture_redirects_when_unauthenticated(client):
    for method, path in (
        ("get", "/profile/picture"),
        ("post", "/profile/picture/upload"),
        ("post", "/profile/picture/remove"),
    ):
        resp = getattr(client, method)(path)
        assert resp.status_code == 302
        assert "login" in resp.headers["Location"]


def test_profile_picture_view_renders(client):
    _login(client)
    with patch(
        "controllers.common.profile_picture_controller.ProfilePicture.get_picture",
        return_value=None,
    ) as mock_get:
        resp = client.get("/profile/picture")
    assert resp.status_code == 200
    mock_get.assert_called_once_with(10)


def test_profile_picture_upload_paths(client):
    _login(client)

    # Missing file part
    resp = client.post("/profile/picture/upload", data={})
    assert resp.status_code == 302
    assert "/profile/picture" in resp.headers["Location"]

    # Empty filename
    resp = client.post(
        "/profile/picture/upload",
        data={"picture": (io.BytesIO(b""), "")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 302
    assert "/profile/picture" in resp.headers["Location"]

    # Successful upload
    with patch(
        "controllers.common.profile_picture_controller.ProfilePicture.save_picture",
    ) as mock_save:
        resp = client.post(
            "/profile/picture/upload",
            data={"picture": (io.BytesIO(b"pngbytes"), "avatar.png")},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 302
    assert "/profile/picture" in resp.headers["Location"]
    mock_save.assert_called_once()
    args = mock_save.call_args.args
    assert args[:3] == (10, "avatar.png", b"pngbytes")
    assert args[3].replace("\\", "/").endswith("uploads/profile_pictures")

    # Validation error from model
    with patch(
        "controllers.common.profile_picture_controller.ProfilePicture.save_picture",
        side_effect=ProfilePictureError("Invalid image."),
    ):
        resp = client.post(
            "/profile/picture/upload",
            data={"picture": (io.BytesIO(b"bad"), "notes.txt")},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 302
    assert "/profile/picture" in resp.headers["Location"]


def test_profile_picture_remove(client):
    _login(client)
    with patch(
        "controllers.common.profile_picture_controller.ProfilePicture.remove_picture",
    ) as mock_rm:
        resp = client.post("/profile/picture/remove")
    assert resp.status_code == 302
    assert "/profile/picture" in resp.headers["Location"]
    mock_rm.assert_called_once()
    assert mock_rm.call_args.args == (10,)
    assert "static_root" in mock_rm.call_args.kwargs
