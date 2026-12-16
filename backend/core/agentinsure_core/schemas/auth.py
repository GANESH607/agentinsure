"""Pydantic schemas for authentication and SMTP email OTP verification."""

from pydantic import EmailStr, Field

from agentinsure_core.schemas.base import Schema


class RegisterRequest(Schema):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class VerifyOTPRequest(Schema):
    email: EmailStr
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendOTPRequest(Schema):
    email: EmailStr


class LoginRequest(Schema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserRead(Schema):
    id: int
    full_name: str
    email: str
    is_verified: bool


class AuthResponse(Schema):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class OTPStatusResponse(Schema):
    message: str
    email: str
    otp_sent: bool = True
    dev_otp: str | None = None
