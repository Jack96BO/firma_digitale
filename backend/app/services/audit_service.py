import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.models import AuditEvent


class AuditService:
    @staticmethod
    def _compute_hash(previous_hash: str, payload: dict) -> str:
        raw = previous_hash + json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def append_event(
        db: Session,
        *,
        spid_session_id: str,
        user_id: str,
        signature_type: str,
        document_hash: str,
        transaction_id: str,
        details: dict,
    ) -> AuditEvent:
        last = db.execute(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1)).scalar_one_or_none()
        previous_hash = last.current_hash if last else "0" * 64

        payload = {
            "spid_session_id": spid_session_id,
            "user_id": user_id,
            "signature_type": signature_type,
            "document_hash": document_hash,
            "transaction_id": transaction_id,
            "details": details,
        }
        current_hash = AuditService._compute_hash(previous_hash, payload)

        event = AuditEvent(
            previous_hash=previous_hash,
            current_hash=current_hash,
            spid_session_id=spid_session_id,
            user_id=user_id,
            signature_type=signature_type,
            document_hash=document_hash,
            transaction_id=transaction_id,
            details_json=json.dumps(details, ensure_ascii=True),
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    @staticmethod
    def list_events(db: Session, *, limit: int = 500) -> list[AuditEvent]:
        safe_limit = max(1, min(limit, 5000))
        result = db.execute(select(AuditEvent).order_by(AuditEvent.id.asc()).limit(safe_limit))
        return list(result.scalars().all())

    @staticmethod
    def verify_chain(events: list[AuditEvent]) -> dict:
        if not events:
            return {"valid": True, "checked": 0}

        expected_previous_hash = "0" * 64
        for event in events:
            if event.previous_hash != expected_previous_hash:
                return {
                    "valid": False,
                    "checked": event.id,
                    "reason": "previous_hash mismatch",
                }

            payload = {
                "spid_session_id": event.spid_session_id,
                "user_id": event.user_id,
                "signature_type": event.signature_type,
                "document_hash": event.document_hash,
                "transaction_id": event.transaction_id,
                "details": json.loads(event.details_json),
            }
            recalculated = AuditService._compute_hash(event.previous_hash, payload)
            if recalculated != event.current_hash:
                return {
                    "valid": False,
                    "checked": event.id,
                    "reason": "current_hash mismatch",
                }

            expected_previous_hash = event.current_hash

        return {"valid": True, "checked": len(events)}
