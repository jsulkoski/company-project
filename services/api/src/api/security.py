from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.hash import bcrypt

from api.config import get_settings
from api.database import AuthDatabase, get_database
from api.services import get_user_by_email, get_user_by_id

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def create_access_token(user_id: str) -> str:
    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": user_id, "exp": expires_at},
        settings.secret_key.get_secret_value(),
        algorithm=settings.algorithm,
    )


def authenticate_user(database: AuthDatabase, email: str, password: str) -> dict | None:
    user = get_user_by_email(database, email)
    if user is None or not user.get("is_active", False):
        return None
    if len(password.encode("utf-8")) > 72:
        return None
    try:
        valid = bcrypt.verify(password, user["hashed_password"])
    except (ValueError, TypeError):
        return None
    return user if valid else None


def get_current_user(
    token: str = Depends(oauth2_scheme), database: AuthDatabase = Depends(get_database)
) -> dict:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.secret_key.get_secret_value(), algorithms=[settings.algorithm])
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise unauthorized
    except (JWTError, ValueError, TypeError):
        raise unauthorized from None
    user = get_user_by_id(database, subject)
    if user is None or not user.get("is_active", False):
        raise unauthorized
    return user
