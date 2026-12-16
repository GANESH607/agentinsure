"""Authentication and SMTP email OTP endpoints."""

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from agentinsure_core.database.session import get_db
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
from api.services.auth_service import (
    get_current_user,
    login_user,
    register_user,
    resend_otp,
    verify_otp,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=OTPStatusResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> OTPStatusResponse:
    return register_user(db, payload)


@router.post("/verify-otp", response_model=AuthResponse)
def verify_email_otp(payload: VerifyOTPRequest, db: Session = Depends(get_db)) -> AuthResponse:
    return verify_otp(db, payload)


@router.post("/resend-otp", response_model=OTPStatusResponse)
def resend_email_otp(payload: ResendOTPRequest, db: Session = Depends(get_db)) -> OTPStatusResponse:
    return resend_otp(db, payload)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    return login_user(db, payload)


@router.get("/me", response_model=UserRead)
def me(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> UserRead:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApplicationError("Missing bearer token", status_code=401)
    token = authorization.split(" ", 1)[1].strip()
    return get_current_user(db, token)
