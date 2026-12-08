import base64
import html
import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from starlette.concurrency import run_in_threadpool

from api.config import get_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/applications", tags=["applications"])


class ApplicationSubmission(BaseModel):
    first_name: str = Field(min_length=2, max_length=100)
    last_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=6, max_length=20)
    current_position: str = Field(min_length=2, max_length=200)
    years_experience: int = Field(ge=0, le=60)
    industry: str = Field(min_length=1, max_length=50)
    position_type: str = Field(pattern="^(executive|mid-management|both)$")
    english_level: str = Field(min_length=1, max_length=30)
    referral_source: str = Field(min_length=1, max_length=50)
    comments: str = Field(default="", max_length=1000)
    model_config = ConfigDict(extra="forbid")


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def submit_application(
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    current_position: str = Form(...),
    years_experience: int = Form(...),
    industry: str = Form(...),
    position_type: str = Form(...),
    english_level: str = Form(...),
    referral_source: str = Form(...),
    comments: str = Form(""),
    cv_upload: UploadFile = File(...),
) -> dict[str, str]:
    settings = get_settings()
    if settings.resend_api_key is None:
        logger.error("Application email delivery requested but RESEND_API_KEY is not configured")
        raise HTTPException(status_code=503, detail="Application email is not configured")

    try:
        application = ApplicationSubmission(
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            current_position=current_position,
            years_experience=years_experience,
            industry=industry,
            position_type=position_type,
            english_level=english_level,
            referral_source=referral_source,
            comments=comments,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Application fields are invalid") from exc

    filename = cv_upload.filename or ""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in {"pdf", "doc", "docx", "txt"}:
        raise HTTPException(status_code=422, detail="CV must be PDF, DOC, DOCX, or TXT")
    cv_bytes = await cv_upload.read(5 * 1024 * 1024 + 1)
    if not cv_bytes or len(cv_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=422, detail="CV must be no larger than 5 MB")

    # Import lazily to keep the API usable when email delivery is not configured.
    import resend

    values = application.model_dump()
    safe_values = {key: html.escape(str(value)) for key, value in values.items()}
    email_html = "<h1>New talent application</h1><dl>" + "".join(
        f"<dt><strong>{html.escape(key.replace('_', ' ').title())}</strong></dt>"
        f"<dd>{safe_values[key]}</dd>"
        for key in values
    ) + "</dl>"

    resend.api_key = settings.resend_api_key.get_secret_value()
    try:
        result = await run_in_threadpool(
            resend.Emails.send,
            {
                "from": settings.resend_from_email,
                "to": [settings.resend_to_email],
                "reply_to": str(application.email),
                "subject": f"Talent application: {application.first_name} {application.last_name}",
                "html": email_html,
                "attachments": [
                    {"filename": filename, "content": base64.b64encode(cv_bytes).decode("ascii")}
                ],
            },
        )
    except Exception as exc:
        logger.exception("Resend application delivery failed")
        raise HTTPException(status_code=502, detail="Could not deliver application email") from exc

    if getattr(result, "error", None):
        logger.error("Resend rejected application email: %s", result.error)
        raise HTTPException(status_code=502, detail="Could not deliver application email")

    return {"status": "accepted"}
