import secrets

from fastapi import APIRouter, Query

from app.core.schemas import SpidCallbackResponse, SpidLoginUrlResponse
from app.services.spid_service import SpidService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/spid/login-url", response_model=SpidLoginUrlResponse)
def spid_login_url() -> SpidLoginUrlResponse:
    state = secrets.token_urlsafe(20)
    return SpidLoginUrlResponse(login_url=SpidService.build_login_url(state=state))


@router.get("/spid/callback", response_model=SpidCallbackResponse)
def spid_callback(code: str = Query(...), state: str = Query(...)) -> SpidCallbackResponse:
    data = SpidService.parse_callback(code=code, state=state)
    return SpidCallbackResponse(**data)
