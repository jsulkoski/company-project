from fastapi import APIRouter, Depends, HTTPException

from api.database import AuthDatabase, get_database
from api.schemas import ProfileRead, ProfileUpdate
from api.security import get_current_user
from api.services import get_profile_by_user_id, update_profile

router = APIRouter(
    prefix="/profiles",
    tags=["profiles"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/me", response_model=ProfileRead)
def read_my_profile(
    current_user: dict = Depends(get_current_user), database: AuthDatabase = Depends(get_database)
) -> ProfileRead:
    profile = get_profile_by_user_id(database, current_user["id"])
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return ProfileRead.model_validate(profile)


@router.put("/me", response_model=ProfileRead)
def edit_my_profile(
    payload: ProfileUpdate,
    current_user: dict = Depends(get_current_user),
    database: AuthDatabase = Depends(get_database),
) -> ProfileRead:
    return ProfileRead.model_validate(update_profile(database, current_user["id"], payload))
