import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta
from html import escape
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError, jwt
from starlette.concurrency import run_in_threadpool

from api.config import get_settings
from api.database import AuthDatabase, get_database
from api.schemas import (
    AuthMeResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ProfileRead,
    ResetPasswordRequest,
    TokenResponse,
)
from api.security import authenticate_user, create_access_token, get_current_user
from api.services import (
    change_password as update_password,
)
from api.services import (
    get_profile_by_user_id,
    get_user_by_email,
    reset_password_with_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)
RESET_TOKEN_MINUTES = 30
RESET_REQUEST_LIMIT = 3
RESET_REQUEST_WINDOW = timedelta(hours=1)


def _record_reset_event(database: AuthDatabase, request: Request, outcome: str) -> None:
    database.password_reset_audit.insert(
        {
            "event": "password_reset",
            "outcome": outcome,
            "timestamp": datetime.now(UTC).isoformat(),
            "ip_address": request.client.host if request.client else None,
        }
    )


@router.post("/login", response_model=TokenResponse)
def login(
    form: OAuth2PasswordRequestForm = Depends(), database: AuthDatabase = Depends(get_database)
) -> TokenResponse:
    user = authenticate_user(database, form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_access_token(user["id"]))


@router.post("/forgot-password", status_code=status.HTTP_200_OK)
async def forgot_password(
    payload: ForgotPasswordRequest,
    database: AuthDatabase = Depends(get_database),
) -> dict[str, str]:
    # Always return the same response; don't reveal whether an account exists.
    settings = get_settings()
    email = str(payload.email).casefold()
    now = datetime.now(UTC)
    email_hash = hmac.new(
        settings.secret_key.get_secret_value().encode("utf-8"),
        email.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    allowed = database.allow_password_reset_request(
        email_hash,
        now.isoformat(),
        (now - RESET_REQUEST_WINDOW).isoformat(),
        RESET_REQUEST_LIMIT,
    )
    user = get_user_by_email(database, email) if allowed else None
    if user is not None and user.get("is_active", False):
        if settings.resend_api_key is not None:
            import resend

            issued_at = datetime.now(UTC)
            expires_at = issued_at + timedelta(minutes=RESET_TOKEN_MINUTES)
            settings_claims = {
                "sub": user["id"],
                "purpose": "password_reset",
                "iat": issued_at,
                "exp": expires_at,
                "jti": secrets.token_urlsafe(16),
            }
            signed_token = jwt.encode(
                settings_claims,
                settings.secret_key.get_secret_value(),
                algorithm=settings.algorithm,
            )
            database.password_reset_tokens.insert(
                {
                    "token_hash": hashlib.sha256(signed_token.encode("utf-8")).hexdigest(),
                    "user_id": user["id"],
                    "expires_at": expires_at.isoformat(),
                    "used": False,
                }
            )
            reset_url = f"{settings.reset_password_url}?{urlencode({'token': signed_token})}"
            escaped_url = escape(reset_url, quote=True)
            email_html = (
                '<div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:24px;'
                'line-height:1.6;color:#1f2937">'
                '<h1 style="font-size:24px">Reset your password</h1>'
                '<p>We received a request to reset your Nexova account password.</p>'
                f'<p><a href="{escaped_url}" style="display:inline-block;padding:12px 20px;'
                'background:#4f46e5;color:#fff;text-decoration:none;border-radius:6px">'
                'Choose a new password</a></p>'
                f'<p>This link expires in {RESET_TOKEN_MINUTES} minutes and can only be used once.</p>'
                '<p>If you did not request this, you can ignore this email.</p></div>'
            )
            resend.api_key = settings.resend_api_key.get_secret_value()
            try:
                result = await run_in_threadpool(
                    resend.Emails.send,
                    {
                        "from": settings.resend_from_email,
                        "to": [user["email"]],
                        "subject": "Reset your Nexova password",
                        "html": email_html,
                        "text": (
                            "We received a request to reset your Nexova password. "
                            f"Open this link within {RESET_TOKEN_MINUTES} minutes: {reset_url}"
                        ),
                    },
                )
                if getattr(result, "error", None):
                    logger.error("Resend rejected password reset email")
            except Exception:
                logger.exception("Could not send password reset email")
        else:
            logger.error("Password reset requested but RESEND_API_KEY is not configured")
    return {"message": "If that address is registered, you'll receive a reset link shortly."}


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    database: AuthDatabase = Depends(get_database),
) -> dict[str, str]:
    settings = get_settings()
    try:
        claims = jwt.decode(
            payload.token,
            settings.secret_key.get_secret_value(),
            algorithms=[settings.algorithm],
        )
        if claims.get("purpose") != "password_reset" or not isinstance(claims.get("sub"), str):
            raise JWTError("Invalid reset token purpose")
    except (JWTError, ValueError, TypeError):
        _record_reset_event(database, request, "rejected")
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired") from None

    if not reset_password_with_token(database, payload.token, payload.new_password):
        _record_reset_event(database, request, "rejected")
        raise HTTPException(status_code=400, detail="Reset token is invalid, expired, or already used")
    _record_reset_event(database, request, "succeeded")
    return {"message": "Password has been reset successfully."}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
    database: AuthDatabase = Depends(get_database),
) -> dict[str, str]:
    if not authenticate_user(database, current_user["email"], payload.current_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    update_password(database, current_user["id"], payload.new_password)
    return {"message": "Password changed successfully."}


@router.get("/me", response_model=AuthMeResponse)
def auth_me(
    current_user: dict = Depends(get_current_user), database: AuthDatabase = Depends(get_database)
) -> AuthMeResponse:
    profile = get_profile_by_user_id(database, current_user["id"])
    return AuthMeResponse(
        email=current_user["email"],
        role=current_user["role"],
        profile=ProfileRead.model_validate(profile) if profile else None,
    )
