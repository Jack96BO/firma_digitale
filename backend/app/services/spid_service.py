from urllib.parse import urlencode

from app.core.config import settings


class SpidService:
    @staticmethod
    def build_login_url(state: str) -> str:
        query = {
            "client_id": settings.spid_broker_client_id,
            "redirect_uri": settings.spid_broker_redirect_uri,
            "response_type": "code",
            "scope": settings.spid_scopes,
            "state": state,
        }
        return f"{settings.spid_broker_auth_url}?{urlencode(query)}"

    @staticmethod
    def parse_callback(code: str, state: str) -> dict:
        # In produzione: scambio code->token e validazione firme/claims lato broker SPID.
        return {
            "spid_session_id": f"spid-{state[:12]}",
            "user_display_name": "Utente SPID",
            "user_id": f"uid-{code[:8]}",
        }
