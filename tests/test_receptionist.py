from app import create_app


def client_as(role):
    client = create_app("testing").test_client()
    if role:
        with client.session_transaction() as s:
            s["user_id"] = 1
            s["role"] = role
    return client


def test_patient_cannot_open_reception_page():
    assert client_as("patient").get("/reception/appointments").status_code == 403


def test_visitor_is_redirected_to_login():
    response = client_as(None).get("/reception/appointments")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_receptionist_can_open_reception_page():
    assert client_as("receptionist").get("/reception/appointments").status_code == 200


def test_unknown_status_filter_is_rejected():
    response = client_as("receptionist").get("/reception/appointments?status=Hacked")
    assert response.status_code == 400


def test_patient_cannot_open_book_page():
    assert client_as("patient").get("/reception/book").status_code == 403


def test_receptionist_can_open_book_page():
    assert client_as("receptionist").get("/reception/book").status_code == 200


def test_book_page_with_unknown_patient_still_renders():
    response = client_as("receptionist").get("/reception/book?patient_id=999999999")
    assert response.status_code == 200