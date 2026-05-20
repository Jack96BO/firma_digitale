import hashlib
import os
import base64

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db_session
from app.core.schemas import FeaCompleteRequest, FeaCompleteResponse, StartSignatureResponse
from app.services.audit_service import AuditService
from app.services.fea_service import FeaService
from app.services.pades_service import PadesService
from app.services.qes_service import QesService

router = APIRouter(prefix="/signature", tags=["signature"])


def _build_user_id_from_session(spid_session_id: str) -> str:
    return f"user-{hashlib.sha256(spid_session_id.encode('utf-8')).hexdigest()[:12]}"


@router.post("/start", response_model=StartSignatureResponse)
async def start_signature(
    spid_session_id: str = Form(...),
    signature_type: str = Form(...),
    pdf_file: UploadFile = File(...),
    db: Session = Depends(get_db_session),
) -> StartSignatureResponse:
    if signature_type not in {"FEA", "QES"}:
        raise HTTPException(status_code=400, detail="signature_type deve essere FEA o QES")

    if pdf_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Caricare un file PDF")

    pdf_bytes = await pdf_file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="PDF vuoto")

    user_id = _build_user_id_from_session(spid_session_id)
    document_hash = hashlib.sha256(pdf_bytes).hexdigest()

    if signature_type == "FEA":
        fea_data = FeaService.start_fea(spid_session_id=spid_session_id, user_id=user_id, pdf_bytes=pdf_bytes)

        AuditService.append_event(
            db,
            spid_session_id=spid_session_id,
            user_id=user_id,
            signature_type="FEA",
            document_hash=document_hash,
            transaction_id=fea_data["transaction_id"],
            details={
                "status": fea_data["status"],
                "challenge": fea_data["challenge"],
            },
        )

        return StartSignatureResponse(
            transaction_id=fea_data["transaction_id"],
            signature_type="FEA",
            status=fea_data["status"],
            notes=fea_data["notes"],
        )

    qes_data = await QesService.start_qes(user_id=user_id, document_hash=document_hash)

    AuditService.append_event(
        db,
        spid_session_id=spid_session_id,
        user_id=user_id,
        signature_type="QES",
        document_hash=document_hash,
        transaction_id=qes_data["transaction_id"],
        details={
            "status": qes_data["status"],
            "redirect_url": qes_data.get("redirect_url"),
        },
    )

    return StartSignatureResponse(
        transaction_id=qes_data["transaction_id"],
        signature_type="QES",
        status=qes_data["status"],
        redirect_url=qes_data.get("redirect_url"),
        notes=qes_data.get("notes"),
    )


@router.post("/fea/complete", response_model=FeaCompleteResponse)
def complete_fea_signature(payload: FeaCompleteRequest, db: Session = Depends(get_db_session)) -> FeaCompleteResponse:
    try:
        result = FeaService.complete_fea(payload.transaction_id, payload.webauthn_assertion)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tx = FeaService.get_transaction(payload.transaction_id)
    if tx is None:
        raise HTTPException(status_code=404, detail="Transazione non trovata")

    try:
        original_pdf = base64.b64decode(tx["pdf_b64"])
        signed_pdf = PadesService.sign_pdf_with_ephemeral_cert(
            pdf_bytes=original_pdf,
            cert_pem=tx["ephemeral_cert_pem"],
            private_key_pem=tx["ephemeral_private_key_pem"],
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Errore firma PAdES-LT: {exc}") from exc

    os.makedirs(settings.artifacts_dir, exist_ok=True)
    output_path = os.path.join(settings.artifacts_dir, f"{payload.transaction_id}_signed.pdf")
    with open(output_path, "wb") as signed_file:
        signed_file.write(signed_pdf)

    AuditService.append_event(
        db,
        spid_session_id=tx["spid_session_id"],
        user_id=tx["user_id"],
        signature_type="FEA",
        document_hash=tx["document_hash"],
        transaction_id=payload.transaction_id,
        details={
            "status": result["status"],
            "assertion_keys": list(payload.webauthn_assertion.keys()),
            "signed_pdf_path": output_path,
        },
    )

    return FeaCompleteResponse(
        transaction_id=result["transaction_id"],
        status=result["status"],
        signed_artifact_ref=output_path,
    )


@router.get("/qes/callback")
def qes_callback(tx: str, status: str = "COMPLETED") -> dict:
    return {
        "transaction_id": tx,
        "status": status,
        "next_step": "Recuperare documento firmato da endpoint QTSP e consolidare audit trail.",
    }


@router.get("/qes/result/{transaction_id}")
async def qes_result(transaction_id: str, db: Session = Depends(get_db_session)) -> dict:
    result = await QesService.get_qes_result(transaction_id)

    AuditService.append_event(
        db,
        spid_session_id="qes-callback",
        user_id="qes-user",
        signature_type="QES",
        document_hash="n/a",
        transaction_id=transaction_id,
        details={
            "status": result.get("status"),
            "has_signed_document": bool(result.get("signed_document")),
        },
    )
    return result
