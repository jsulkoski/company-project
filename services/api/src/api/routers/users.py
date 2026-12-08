from fastapi import APIRouter, Depends, HTTPException, status

from api.database import AuthDatabase, get_database
from api.schemas import UserCreate, UserRead, UserUpdate
from api.security import get_current_user
from api.services import (
    create_user,
    delete_user,
    get_user_by_id,
    list_users,
    update_user,
)

router = APIRouter(prefix="/users", tags=["users"])
protected_router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(get_current_user)],
)


def _admin_only(current_user: dict) -> None:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required")


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserCreate, database: AuthDatabase = Depends(get_database)) -> UserRead:
    return UserRead.model_validate(create_user(database, payload))


@protected_router.get("", response_model=list[UserRead])
def read_users(
    current_user: dict = Depends(get_current_user), database: AuthDatabase = Depends(get_database)
) -> list[UserRead]:
    return [UserRead.model_validate(user) for user in list_users(database)]


@protected_router.get("/{user_id}", response_model=UserRead)
def read_user(
    user_id: str,
    current_user: dict = Depends(get_current_user),
    database: AuthDatabase = Depends(get_database),
) -> UserRead:
    if user_id != current_user["id"]:
        _admin_only(current_user)
    user = get_user_by_id(database, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return UserRead.model_validate({key: value for key, value in user.items() if key != "hashed_password"})


@protected_router.put("/{user_id}", response_model=UserRead)
def edit_user(
    user_id: str,
    payload: UserUpdate,
    current_user: dict = Depends(get_current_user),
    database: AuthDatabase = Depends(get_database),
) -> UserRead:
    if user_id != current_user["id"] or payload.role is not None:
        _admin_only(current_user)
    return UserRead.model_validate(update_user(database, user_id, payload))


@protected_router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_user(
    user_id: str,
    current_user: dict = Depends(get_current_user),
    database: AuthDatabase = Depends(get_database),
) -> None:
    if user_id != current_user["id"]:
        _admin_only(current_user)
    if not delete_user(database, user_id):
        raise HTTPException(status_code=404, detail="User not found")
