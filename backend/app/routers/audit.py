import csv
import io
import json
import zipfile
from datetime import datetime, UTC

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db_session
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/events")
def get_events(limit: int = Query(default=200, ge=1, le=5000), db: Session = Depends(get_db_session)) -> dict:
    events = AuditService.list_events(db, limit=limit)
    chain_check = AuditService.verify_chain(events)
    data = [
        {
            "id": e.id,
            "previous_hash": e.previous_hash,
            "current_hash": e.current_hash,
            "spid_session_id": e.spid_session_id,
            "user_id": e.user_id,
            "signature_type": e.signature_type,
            "document_hash": e.document_hash,
            "transaction_id": e.transaction_id,
            "details": json.loads(e.details_json),
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]
    return {
        "count": len(data),
        "chain": chain_check,
        "events": data,
    }


@router.get("/export")
def export_audit(
    format: str = Query(default="zip", pattern="^(json|csv|zip)$"),
    limit: int = Query(default=1000, ge=1, le=5000),
    db: Session = Depends(get_db_session),
) -> Response:
    events = AuditService.list_events(db, limit=limit)
    chain_check = AuditService.verify_chain(events)

    event_rows = [
        {
            "id": e.id,
            "previous_hash": e.previous_hash,
            "current_hash": e.current_hash,
            "spid_session_id": e.spid_session_id,
            "user_id": e.user_id,
            "signature_type": e.signature_type,
            "document_hash": e.document_hash,
            "transaction_id": e.transaction_id,
            "details": json.loads(e.details_json),
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]

    package = {
        "generated_at": datetime.now(UTC).isoformat(),
        "count": len(event_rows),
        "chain": chain_check,
        "events": event_rows,
    }

    if format == "json":
        payload = json.dumps(package, ensure_ascii=True, indent=2).encode("utf-8")
        return Response(
            content=payload,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=audit_evidenze.json"},
        )

    csv_buffer = io.StringIO()
    writer = csv.DictWriter(
        csv_buffer,
        fieldnames=[
            "id",
            "previous_hash",
            "current_hash",
            "spid_session_id",
            "user_id",
            "signature_type",
            "document_hash",
            "transaction_id",
            "details",
            "created_at",
        ],
    )
    writer.writeheader()
    for row in event_rows:
        writer.writerow(
            {
                "id": row["id"],
                "previous_hash": row["previous_hash"],
                "current_hash": row["current_hash"],
                "spid_session_id": row["spid_session_id"],
                "user_id": row["user_id"],
                "signature_type": row["signature_type"],
                "document_hash": row["document_hash"],
                "transaction_id": row["transaction_id"],
                "details": json.dumps(row["details"], ensure_ascii=True),
                "created_at": row["created_at"],
            }
        )

    csv_payload = csv_buffer.getvalue().encode("utf-8")
    if format == "csv":
        return Response(
            content=csv_payload,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=audit_evidenze.csv"},
        )

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("audit_evidenze.json", json.dumps(package, ensure_ascii=True, indent=2))
        archive.writestr("audit_evidenze.csv", csv_buffer.getvalue())

    return Response(
        content=zip_buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=audit_evidenze.zip"},
    )
