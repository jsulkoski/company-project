from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import applications, auth, profiles, system, users
from api.security import get_current_user

app = FastAPI(title="Nexova API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(applications.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(users.protected_router)
app.include_router(profiles.router)
app.include_router(system.router)


@app.get("/health", tags=["system"])
def health(current_user: dict = Depends(get_current_user)) -> dict[str, str]:
    return {"status": "ok", "user_uuid": current_user["id"]}
