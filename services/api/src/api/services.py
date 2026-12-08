from datetime import UTC, datetime
import hashlib
from threading import RLock
from uuid import uuid4

from fastapi import HTTPException, status
from passlib.hash import bcrypt
from tinydb import Query

from api.database import AuthDatabase
from api.schemas import ProfileCreate, ProfileUpdate, UserCreate, UserRole, UserUpdate

_write_lock = RLock()


def _public_user(user: dict) -> dict:
    return {key: value for key, value in user.items() if key != "hashed_password"}


def get_user_by_id(database: AuthDatabase, user_id: str) -> dict | None:
    return database.users.get(Query().id == user_id)


def get_user_by_email(database: AuthDatabase, email: str) -> dict | None:
    return database.users.get(Query().email == email.casefold())


def create_user(database: AuthDatabase, payload: UserCreate) -> dict:
    email = str(payload.email).casefold()
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Password must not exceed 72 UTF-8 bytes")

    user_id = str(uuid4())
    record = {
        "id": user_id,
        "email": email,
        "hashed_password": bcrypt.hash(payload.password),
        "is_active": True,
        "role": UserRole.USER.value,
        "created_at": datetime.now(UTC).isoformat(),
    }
    with _write_lock:
        if get_user_by_email(database, email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        database.users.insert(record)
        try:
            create_profile(
                database,
                user_id,
                ProfileCreate(
                    name=payload.name or email.split("@", 1)[0],
                    phone=payload.phone,
                    address=payload.address,
                ),
            )
        except Exception:
            database.users.remove(Query().id == user_id)
            raise
    return _public_user(record)


def list_users(database: AuthDatabase) -> list[dict]:
    return [_public_user(user) for user in database.users]


def update_user(database: AuthDatabase, user_id: str, payload: UserUpdate) -> dict:
    with _write_lock:
        user = get_user_by_id(database, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        changes = payload.model_dump(exclude_unset=True)
        if "email" in changes:
            email = str(changes["email"]).casefold()
            existing = get_user_by_email(database, email)
            if existing is not None and existing["id"] != user_id:
                raise HTTPException(status_code=409, detail="Email already registered")
            changes["email"] = email
        if "password" in changes:
            password = changes.pop("password")
            if len(password.encode("utf-8")) > 72:
                raise HTTPException(status_code=422, detail="Password must not exceed 72 UTF-8 bytes")
            changes["hashed_password"] = bcrypt.hash(password)
        if "role" in changes and changes["role"] is not None:
            changes["role"] = changes["role"].value
        if changes:
            database.users.update(changes, Query().id == user_id)
        return _public_user(get_user_by_id(database, user_id))


def change_password(database: AuthDatabase, user_id: str, new_password: str) -> None:
    if len(new_password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Password must not exceed 72 UTF-8 bytes")
    with _write_lock:
        if get_user_by_id(database, user_id) is None:
            raise HTTPException(status_code=404, detail="User not found")
        database.users.update({"hashed_password": bcrypt.hash(new_password)}, Query().id == user_id)


def reset_password_with_token(database: AuthDatabase, token: str, new_password: str) -> bool:
    if len(new_password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Password must not exceed 72 UTF-8 bytes")
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with _write_lock:
        record = database.password_reset_tokens.get(Query().token_hash == token_hash)
        if record is None or record.get("used"):
            return None
        expires_at = datetime.fromisoformat(record["expires_at"])
        if expires_at <= datetime.now(UTC):
            return False
        if get_user_by_id(database, record["user_id"]) is None:
            return False
        database.users.update(
            {"hashed_password": bcrypt.hash(new_password)}, Query().id == record["user_id"]
        )
        database.password_reset_tokens.update({"used": True}, Query().token_hash == token_hash)
        return True


def delete_user(database: AuthDatabase, user_id: str) -> bool:
    with _write_lock:
        if get_user_by_id(database, user_id) is None:
            return False
        database.profiles.remove(Query().user_id == user_id)
        database.users.remove(Query().id == user_id)
        return True


def create_profile(database: AuthDatabase, user_id: str, payload: ProfileCreate) -> dict:
    if get_profile_by_user_id(database, user_id) is not None:
        raise HTTPException(status_code=409, detail="Profile already exists")
    profile = {"id": str(uuid4()), "user_id": user_id, **payload.model_dump()}
    database.profiles.insert(profile)
    return profile


def get_profile_by_user_id(database: AuthDatabase, user_id: str) -> dict | None:
    return database.profiles.get(Query().user_id == user_id)


def update_profile(database: AuthDatabase, user_id: str, payload: ProfileUpdate) -> dict:
    profile = get_profile_by_user_id(database, user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    changes = payload.model_dump(exclude_unset=True)
    database.profiles.update(changes, Query().user_id == user_id)
    return get_profile_by_user_id(database, user_id)
