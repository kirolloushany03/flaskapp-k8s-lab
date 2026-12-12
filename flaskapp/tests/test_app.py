import json
import os
import sys
from unittest.mock import MagicMock

import pytest
import app as flask_module  # noqa: E402

# Allow importing app.py from the parent flaskapp/ directory
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import app as flask_module


@pytest.fixture
def client():
    flask_module.app.config["TESTING"] = True
    with flask_module.app.test_client() as test_client:
        yield test_client


def test_home_page_returns_200(client):
    response = client.get("/")
    assert response.status_code == 200


def test_signup_and_signin_pages_return_200(client):
    assert client.get("/showSignUp").status_code == 200
    assert client.get("/showSignIn").status_code == 200


def test_user_home_requires_session(client):
    response = client.get("/userHome")
    assert response.status_code == 200
    assert b"Unauthorized Access" in response.data


def test_logout_redirects_home(client):
    with client.session_transaction() as sess:
        sess["user"] = 10
    response = client.get("/logout")
    assert response.status_code == 302
    assert response.location.endswith("/")


def test_signup_success_with_mocked_db(client, monkeypatch):
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = ()
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    monkeypatch.setattr(flask_module.mysql, "connect", lambda: mock_conn)

    response = client.post(
        "/signUp",
        data={
            "inputName": "Test User",
            "inputEmail": "test@example.com",
            "inputPassword": "secret",
        },
    )
    assert response.status_code == 200
    payload = json.loads(response.data.decode("utf-8"))
    assert payload["message"] == "User created successfully !"
    mock_conn.commit.assert_called_once()


def test_validate_login_success_with_mocked_db(client, monkeypatch):
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = ((10, "ahmed", "ahmed", "ahmed"),)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    monkeypatch.setattr(flask_module.mysql, "connect", lambda: mock_conn)

    response = client.post(
        "/validateLogin",
        data={"inputEmail": "ahmed", "inputPassword": "ahmed"},
    )
    assert response.status_code == 302
    assert response.location.endswith("/userHome")