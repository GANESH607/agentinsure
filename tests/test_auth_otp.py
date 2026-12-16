"""Unit tests for authentication and SMTP email OTP verification."""

import pytest

from api.services import auth_service


def test_register_otp_verification_and_login_flow(api_client, monkeypatch):
    sent_otps = []

    def fake_send_otp(to_email: str, full_name: str, otp_code: str):
        sent_otps.append((to_email, full_name, otp_code))
        return None

    monkeypatch.setattr(auth_service, "send_otp_email", fake_send_otp)

    # 1. Register -> sends 6-digit OTP
    reg = api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "password": "StrongPassword123",
        },
    )
    assert reg.status_code == 200
    assert len(sent_otps) == 1
    otp_code = sent_otps[0][2]
    assert len(otp_code) == 6 and otp_code.isdigit()

    # 2. Login before OTP verification is blocked
    pre_login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@example.com", "password": "StrongPassword123"},
    )
    assert pre_login.status_code == 403

    # 3. Wrong OTP is rejected
    bad_otp = api_client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "aarav@example.com", "otp_code": "000000" if otp_code != "000000" else "111111"},
    )
    assert bad_otp.status_code == 400

    # 4. Valid OTP verifies user and returns bearer token
    verify = api_client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "aarav@example.com", "otp_code": otp_code},
    )
    assert verify.status_code == 200
    token = verify.json()["access_token"]
    assert verify.json()["user"]["is_verified"] is True

    # 5. /auth/me validates token
    me = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Aarav Sharma"

    # 6. Login succeeds after verification
    login = api_client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@example.com", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["email"] == "aarav@example.com"
