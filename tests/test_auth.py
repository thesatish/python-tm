"""Tests for authentication, JWT flows, password rules, and account security."""

import httpx
import pytest

from tests.conftest import signup_and_get_headers


async def test_signup_normalizes_email_and_returns_tokens(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "  Aarav Sharma  ",
            "email": "AARAV@Example.COM",
            "password": "StrongPass!123",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["full_name"] == "Aarav Sharma"
    assert body["user"]["email"] == "aarav@example.com"
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]


async def test_signup_duplicate_email_returns_409(client: httpx.AsyncClient) -> None:
    await signup_and_get_headers(client, email="dup@example.com")
    resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Duplicate User",
            "email": "DUP@example.com",
            "password": "StrongPass!123",
        },
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT"


@pytest.mark.parametrize(
    "bad_password",
    [
        "Sh!1a",             # too short
        "alllower!123",      # missing uppercase
        "ALLUPPER!123",      # missing lowercase
        "NoDigitsHere!",     # missing digit
        "NoSpecialChar123",  # missing special char
    ],
)
async def test_signup_rejects_weak_passwords(client: httpx.AsyncClient, bad_password: str) -> None:
    resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Weak Pass User",
            "email": "weak@example.com",
            "password": bad_password,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_signup_rejects_extra_fields(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Sneaky User",
            "email": "sneaky@example.com",
            "password": "StrongPass!123",
            "is_admin": True,
        },
    )
    assert resp.status_code == 422


async def test_login_json_and_oauth2_token_endpoints(client: httpx.AsyncClient) -> None:
    await signup_and_get_headers(client, email="login@example.com", password="StrongPass!123")

    # Wrong password
    bad = await client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "WrongPassword!1"},
    )
    assert bad.status_code == 401

    # Valid JSON login
    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "LOGIN@example.com", "password": "StrongPass!123"},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "login@example.com"

    # Valid OAuth2 form login (Swagger Authorize)
    oauth = await client.post(
        "/api/v1/auth/token",
        data={"username": "login@example.com", "password": "StrongPass!123"},
    )
    assert oauth.status_code == 200
    assert "access_token" in oauth.json()
    assert "refresh_token" in oauth.json()


async def test_refresh_token_and_type_enforcement(client: httpx.AsyncClient) -> None:
    _, auth = await signup_and_get_headers(client, email="refresh@example.com")

    # Using access token on /refresh must fail
    bad = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": auth["access_token"]},
    )
    assert bad.status_code == 401

    # Valid refresh token issues a new pair
    ok = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": auth["refresh_token"]},
    )
    assert ok.status_code == 200
    refreshed = ok.json()
    assert refreshed["access_token"] != auth["access_token"]


async def test_me_requires_auth_and_returns_profile(client: httpx.AsyncClient) -> None:
    unauth = await client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    headers, _ = await signup_and_get_headers(client, email="me@example.com")
    resp = await client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@example.com"


async def test_change_password_flow(client: httpx.AsyncClient) -> None:
    headers, _ = await signup_and_get_headers(
        client,
        email="cp@example.com",
        password="OldPassword!1",
    )

    # Wrong current password
    wrong = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPassword!1", "new_password": "NewPassword!2"},
    )
    assert wrong.status_code == 401

    # Same password
    same = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword!1", "new_password": "OldPassword!1"},
    )
    assert same.status_code == 400

    # Successful change
    ok = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword!1", "new_password": "NewPassword!2"},
    )
    assert ok.status_code == 200

    # Old password fails; new password succeeds
    old_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "cp@example.com", "password": "OldPassword!1"},
    )
    assert old_login.status_code == 401

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "cp@example.com", "password": "NewPassword!2"},
    )
    assert new_login.status_code == 200


async def test_avatar_upload_replace_serve_and_delete(client: httpx.AsyncClient) -> None:
    headers, _ = await signup_and_get_headers(client, email="avatar@example.com")

    # Minimal valid PNG header bytes
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    jpeg_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 32

    # Unauthenticated upload rejected
    unauth = await client.post(
        "/api/v1/auth/me/avatar",
        files={"file": ("pic.png", png_bytes, "image/png")},
    )
    assert unauth.status_code == 401

    # Upload valid PNG
    up1 = await client.post(
        "/api/v1/auth/me/avatar",
        headers=headers,
        files={"file": ("pic.png", png_bytes, "image/png")},
    )
    assert up1.status_code == 200
    first_url = up1.json()["avatar_url"]
    assert first_url is not None and first_url.endswith(".png")

    # Serve uploaded PNG
    img_resp = await client.get(first_url)
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"] == "image/png"
    assert img_resp.content == png_bytes

    # Replace with JPEG (old PNG must be removed)
    up2 = await client.post(
        "/api/v1/auth/me/avatar",
        headers=headers,
        files={"file": ("pic.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert up2.status_code == 200
    second_url = up2.json()["avatar_url"]
    assert second_url is not None and second_url.endswith(".jpg")
    assert (await client.get(first_url)).status_code == 404
    assert (await client.get(second_url)).status_code == 200

    # Delete avatar
    deleted = await client.delete("/api/v1/auth/me/avatar", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["avatar_url"] is None
    assert (await client.get(second_url)).status_code == 404


async def test_avatar_validation_rejects_bad_files(client: httpx.AsyncClient) -> None:
    headers, _ = await signup_and_get_headers(client, email="badavatar@example.com")

    # Unsupported MIME type
    bad_type = await client.post(
        "/api/v1/auth/me/avatar",
        headers=headers,
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert bad_type.status_code == 400

    # Spoofed extension / content-type (not a real PNG)
    spoofed = await client.post(
        "/api/v1/auth/me/avatar",
        headers=headers,
        files={"file": ("evil.png", b"not actually a png", "image/png")},
    )
    assert spoofed.status_code == 400

    # Oversized file (> 2 MB)
    huge = b"\x89PNG\r\n\x1a\n" + b"\x00" * (2 * 1024 * 1024 + 10)
    too_big = await client.post(
        "/api/v1/auth/me/avatar",
        headers=headers,
        files={"file": ("huge.png", huge, "image/png")},
    )
    assert too_big.status_code == 400

    # Invalid filename on serve endpoint (path traversal protection)
    traversal = await client.get("/api/v1/auth/avatars/..%2F..%2F.env")
    assert traversal.status_code in (400, 404)
