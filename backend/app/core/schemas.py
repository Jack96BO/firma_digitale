from pydantic import BaseModel, Field


class SpidLoginUrlResponse(BaseModel):
    login_url: str


class SpidCallbackResponse(BaseModel):
    spid_session_id: str
    user_display_name: str
    user_id: str


class StartSignatureResponse(BaseModel):
    transaction_id: str
    signature_type: str
    status: str
    redirect_url: str | None = None
    notes: str | None = None


class FeaCompleteRequest(BaseModel):
    transaction_id: str = Field(min_length=5)
    webauthn_assertion: dict


class FeaCompleteResponse(BaseModel):
    transaction_id: str
    status: str
    signed_artifact_ref: str


class LegalProfileResponse(BaseModel):
    fea_supported: bool
    qes_requires_qtsp: bool
    references: list[str]
