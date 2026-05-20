import uuid
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings


@dataclass(frozen=True)
class QtspProfile:
    name: str
    default_sign_path: str
    default_result_path: str


class QesService:
    _PROFILES = {
        "poste": QtspProfile(name="Poste Italiane", default_sign_path="/signature-requests", default_result_path="/signature-requests/{transaction_id}"),
        "aruba": QtspProfile(name="Aruba", default_sign_path="/v2/signature-requests", default_result_path="/v2/signature-requests/{transaction_id}"),
        "infocert": QtspProfile(name="InfoCert", default_sign_path="/api/signature-requests", default_result_path="/api/signature-requests/{transaction_id}"),
        "namirial": QtspProfile(name="Namirial", default_sign_path="/signature-requests", default_result_path="/signature-requests/{transaction_id}"),
    }

    @staticmethod
    async def start_qes(*, user_id: str, document_hash: str) -> dict:
        payload = {
            "user_id": user_id,
            "document_hash": document_hash,
            "signature_level": "QES",
            "callback_url": settings.qtsp_callback_url,
        }

        if settings.qtsp_mock_mode:
            transaction_id = f"qes-{uuid.uuid4().hex[:16]}"
            return {
                "transaction_id": transaction_id,
                "redirect_url": f"https://firma.poste.it/sign?tx={transaction_id}",
                "status": "REDIRECT_REQUIRED",
                "notes": "Modalita mock attiva. Imposta QTSP_MOCK_MODE=false per chiamata QTSP reale.",
            }

        sign_path = QesService._resolve_sign_path()
        async with httpx.AsyncClient(timeout=20) as client:
            token = await QesService._get_access_token(client)
            response = await client.post(
                f"{settings.qtsp_base_url.rstrip('/')}{sign_path}",
                json=payload,
                headers=QesService._auth_headers(token),
            )
            response.raise_for_status()
            body = response.json()

        tx_id = QesService._extract_value(body, settings.qtsp_transaction_id_field) or f"qes-{uuid.uuid4().hex[:16]}"
        redirect_url = QesService._extract_value(body, settings.qtsp_redirect_url_field)

        return {
            "transaction_id": str(tx_id),
            "redirect_url": redirect_url,
            "status": "REDIRECT_REQUIRED",
            "notes": f"Utente deve completare la firma qualificata sul portale {settings.qtsp_provider_name}.",
        }

    @staticmethod
    async def _get_access_token(client: httpx.AsyncClient) -> str:
        if settings.qtsp_auth_mode == "api_key":
            return ""

        if settings.qtsp_mock_mode:
            return "sandbox-token"

        token_url = settings.qtsp_token_url or f"{settings.qtsp_base_url.rstrip('/')}/oauth/token"
        response = await client.post(
            token_url,
            data={"grant_type": "client_credentials"},
            auth=(settings.qtsp_client_id, settings.qtsp_client_secret),
        )
        response.raise_for_status()
        return response.json()["access_token"]

    @staticmethod
    async def get_qes_result(transaction_id: str) -> dict:
        if settings.qtsp_mock_mode:
            return {
                "transaction_id": transaction_id,
                "status": settings.qtsp_completed_status,
                "signed_document": "",
            }

        result_path = QesService._resolve_result_path(transaction_id)
        async with httpx.AsyncClient(timeout=20) as client:
            token = await QesService._get_access_token(client)
            response = await client.get(
                f"{settings.qtsp_base_url.rstrip('/')}{result_path}",
                headers=QesService._auth_headers(token),
            )
            response.raise_for_status()
            body = response.json()

        status = QesService._extract_value(body, settings.qtsp_status_field)
        signed_document = QesService._extract_value(body, settings.qtsp_signed_document_field)
        return {
            "transaction_id": transaction_id,
            "status": status,
            "signed_document": signed_document,
            "raw": body,
        }

    @staticmethod
    def _auth_headers(token: str) -> dict[str, str]:
        if settings.qtsp_auth_mode == "api_key":
            return {
                "X-API-Key": settings.qtsp_api_key,
                "Content-Type": "application/json",
            }
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _resolve_sign_path() -> str:
        if settings.qtsp_signature_request_path:
            return settings.qtsp_signature_request_path
        profile = QesService._PROFILES.get(settings.qtsp_provider_key.lower())
        return profile.default_sign_path if profile else "/signature-requests"

    @staticmethod
    def _resolve_result_path(transaction_id: str) -> str:
        if settings.qtsp_signature_result_path_template:
            return settings.qtsp_signature_result_path_template.format(transaction_id=transaction_id)
        profile = QesService._PROFILES.get(settings.qtsp_provider_key.lower())
        template = profile.default_result_path if profile else "/signature-requests/{transaction_id}"
        return template.format(transaction_id=transaction_id)

    @staticmethod
    def _extract_value(payload: Any, path: str) -> Any:
        if not path:
            return None
        node = payload
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                return None
            node = node[key]
        return node
