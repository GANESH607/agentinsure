"""Authentication service with PBKDF2 password hashing, HMAC tokens, and SMTP OTP."""

import base64
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import hmac
import json
import logging
import secrets
import smtplib
import ssl

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentinsure_core.config.settings import get_settings
from agentinsure_core.database.models import EmailOTP, User
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.auth import (
    AuthResponse,
    LoginRequest,
    OTPStatusResponse,
    RegisterRequest,
    ResendOTPRequest,
    UserRead,
    VerifyOTPRequest,
)

logger = logging.getLogger(__name__)

OTPSenderFn = Callable[[str, str, str], str | None]


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(digest.hex(), expected_hex)


def create_access_token(user: User) -> str:
    """Create a signed HMAC-SHA256 bearer token for an authenticated user."""
    settings = get_settings()
    exp = int(
        (datetime.now(timezone.utc) + timedelta(hours=settings.auth_token_ttl_hours)).timestamp()
    )
    payload = json.dumps({"sub": user.id, "email": user.email, "exp": exp}).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{sig}"


def decode_access_token(token: str) -> dict[str, object]:
    """Validate signature and expiration of a bearer token."""
    settings = get_settings()
    try:
        payload_b64, sig = token.split(".", 1)
    except ValueError as exc:
        raise ApplicationError("Invalid authentication token", status_code=401) from exc

    expected_sig = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise ApplicationError("Invalid authentication token", status_code=401)

    padding = "=" * (-len(payload_b64) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(payload_b64 + padding).decode("utf-8"))
    except Exception as exc:
        raise ApplicationError("Invalid authentication token", status_code=401) from exc

    if int(data.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
        raise ApplicationError("Authentication token has expired", status_code=401)
    return data


def send_otp_email(to_email: str, full_name: str, otp_code: str) -> str | None:
    """Send a 6-digit verification OTP email via SMTP."""
    settings = get_settings()
    if not settings.smtp_host or not settings.smtp_user or not settings.smtp_password:
        if settings.smtp_dev_fallback:
            logger.warning("SMTP not configured; returning dev_otp for %s", to_email)
            return otp_code
        raise ApplicationError(
            "SMTP is not configured. Set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD in .env.",
            status_code=503,
        )

    sender = settings.smtp_from_email or settings.smtp_user
    msg = EmailMessage()
    msg["Subject"] = "AgentInsure — Your Email Verification OTP"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"Hello {full_name},\n\n"
        f"Your AgentInsure verification code is: {otp_code}\n\n"
        "This code expires in 10 minutes. If you did not request this, please ignore this email.\n\n"
        "— AgentInsure Security"
    )

    smtp_password = settings.smtp_password.replace(" ", "")
    ctx = ssl.create_default_context()
    try:
        if settings.smtp_use_tls:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=ctx)
                server.ehlo()
                server.login(settings.smtp_user, smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=ctx) as server:
                server.login(settings.smtp_user, smtp_password)
                server.send_message(msg)
        logger.info("Sent OTP email via SMTP to %s", to_email)
        return None
    except smtplib.SMTPAuthenticationError as exc:
        logger.warning("SMTP authentication rejected for %s", settings.smtp_user)
        raise ApplicationError(
            "Gmail rejected SMTP_USER / SMTP_PASSWORD (535 BadCredentials). "
            "Use a 16-character Google App Password for SMTP_PASSWORD.",
            status_code=502,
        ) from exc
    except Exception as exc:
        logger.exception("Failed to send OTP email via SMTP to %s", to_email)
        raise ApplicationError(
            f"Failed to send verification email via SMTP: {exc}",
            status_code=502,
        ) from exc


def _create_and_send_otp(
    db: Session,
    email: str,
    full_name: str,
    otp_sender: OTPSenderFn | None = None,
) -> str | None:
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.add(EmailOTP(email=email, otp_code=otp_code, expires_at=expires_at, used=False))
    db.commit()
    sender_fn = otp_sender or send_otp_email
    return sender_fn(email, full_name, otp_code)


def register_user(
    db: Session,
    payload: RegisterRequest,
    otp_sender: OTPSenderFn | None = None,
) -> OTPStatusResponse:
    """Register a user (or update an unverified one) and send an SMTP email OTP."""
    email_norm = str(payload.email).strip().lower()
    existing = db.scalar(select(User).where(User.email == email_norm))
    if existing is not None and existing.is_verified:
        raise ApplicationError("An account with this email already exists", status_code=409)

    if existing is None:
        user = User(
            full_name=payload.full_name.strip(),
            email=email_norm,
            password_hash=hash_password(payload.password),
            is_verified=False,
        )
        db.add(user)
    else:
        existing.full_name = payload.full_name.strip()
        existing.password_hash = hash_password(payload.password)
    db.commit()

    dev_otp = _create_and_send_otp(db, email_norm, payload.full_name.strip(), otp_sender=otp_sender)
    return OTPStatusResponse(
        message="Verification OTP sent to your email.",
        email=email_norm,
        otp_sent=True,
        dev_otp=dev_otp,
    )


def verify_otp(db: Session, payload: VerifyOTPRequest) -> AuthResponse:
    """Verify the 6-digit OTP and return an authenticated bearer token."""
    email_norm = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is None:
        raise ApplicationError("Account not found for this email", status_code=404)

    otp_row = db.scalar(
        select(EmailOTP)
        .where(EmailOTP.email == email_norm, EmailOTP.used.is_(False))
        .order_by(EmailOTP.id.desc())
    )
    if otp_row is None:
        raise ApplicationError("No active OTP found. Please request a new code.", status_code=400)

    exp = otp_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise ApplicationError("OTP has expired. Please request a new code.", status_code=400)

    if not hmac.compare_digest(otp_row.otp_code, payload.otp_code):
        raise ApplicationError("Invalid OTP code", status_code=400)

    otp_row.used = True
    user.is_verified = True
    db.commit()
    db.refresh(user)

    return AuthResponse(
        access_token=create_access_token(user),
        user=UserRead.model_validate(user),
    )


def resend_otp(
    db: Session,
    payload: ResendOTPRequest,
    otp_sender: OTPSenderFn | None = None,
) -> OTPStatusResponse:
    """Send a fresh 6-digit OTP to an unverified user's email."""
    email_norm = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is None:
        raise ApplicationError("Account not found for this email", status_code=404)
    if user.is_verified:
        raise ApplicationError("Email is already verified. Please sign in.", status_code=400)

    dev_otp = _create_and_send_otp(db, email_norm, user.full_name, otp_sender=otp_sender)
    return OTPStatusResponse(
        message="A new verification OTP has been sent to your email.",
        email=email_norm,
        otp_sent=True,
        dev_otp=dev_otp,
    )


def login_user(db: Session, payload: LoginRequest) -> AuthResponse:
    """Authenticate a verified user with email and password."""
    email_norm = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise ApplicationError("Invalid email or password", status_code=401)
    if not user.is_verified:
        raise ApplicationError(
            "Email is not verified yet. Please verify your OTP before signing in.",
            status_code=403,
        )
    return AuthResponse(
        access_token=create_access_token(user),
        user=UserRead.model_validate(user),
    )


def get_current_user(db: Session, token: str) -> UserRead:
    """Resolve a UserRead from a Bearer token."""
    data = decode_access_token(token)
    user = db.get(User, int(data["sub"]))  # type: ignore[arg-type]
    if user is None or not user.is_verified:
        raise ApplicationError("User not found or unverified", status_code=401)
    return UserRead.model_validate(user)
