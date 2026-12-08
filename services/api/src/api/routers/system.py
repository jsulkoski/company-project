from fastapi import APIRouter, Depends

from api.security import get_current_user

router = APIRouter(
    prefix="/system",
    tags=["system"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/status")
def system_status(current_user: dict = Depends(get_current_user)) -> dict[str, str]:
    """Protected system status; business routers should use the same router-level dependency."""
    return {"status": "ok", "user_uuid": current_user["id"]}


@router.get("/identity")
def system_identity(current_user: dict = Depends(get_current_user)) -> dict[str, str]:
    return {"user_uuid": current_user["id"], "role": current_user["role"]}
