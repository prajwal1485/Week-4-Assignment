import importlib

from fastapi.testclient import TestClient


def build_client():
    import main

    importlib.reload(main)
    return TestClient(main.app)


def test_public_info_is_public():
    client = build_client()

    response = client.get("/public/info")

    assert response.status_code == 200
    assert response.json()["message"] == "Welcome stranger! This info is public."


def test_signup_and_login_flow():
    client = build_client()

    signup_response = client.post(
        "/auth/signup",
        json={"email": "demo@example.com", "password": "secret123"},
    )
    assert signup_response.status_code == 201
    assert signup_response.json()["user"]["email"] == "demo@example.com"

    login_response = client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "secret123"},
    )
    assert login_response.status_code == 200
    payload = login_response.json()
    assert "access_token" in payload
    assert "refresh_token" in payload


def test_protected_profile_requires_token():
    client = build_client()

    response = client.get("/protected/profile")

    assert response.status_code == 401
    assert response.json()["error"] == "Access token required"


def test_protected_profile_accepts_valid_token():
    client = build_client()

    signup_response = client.post(
        "/auth/signup",
        json={"email": "profile@example.com", "password": "secret123"},
    )
    assert signup_response.status_code == 201

    login_response = client.post(
        "/auth/login",
        json={"email": "profile@example.com", "password": "secret123"},
    )
    token = login_response.json()["access_token"]

    response = client.get(
        "/protected/profile",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "profile@example.com"
