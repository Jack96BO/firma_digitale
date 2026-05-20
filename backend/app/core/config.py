from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    app_name: str = "FirmaKit Backend"
    app_env: str = "dev"
    backend_host: str = "0.0.0.0"
    backend_port: int = 8106

    database_url: str = "sqlite:///./firmakit.db"

    spid_broker_auth_url: str = "https://idp.example.it/authorize"
    spid_broker_client_id: str = "change-me"
    spid_broker_redirect_uri: str = "http://127.0.0.1:8106/auth/spid/callback"
    spid_scopes: str = "openid profile email"

    qtsp_provider_name: str = "Poste Italiane"
    qtsp_provider_key: str = "poste"
    qtsp_base_url: str = "https://api.qtsp.example"
    qtsp_client_id: str = "change-me"
    qtsp_client_secret: str = "change-me"
    qtsp_api_key: str = ""
    qtsp_auth_mode: str = "oauth2_client_credentials"
    qtsp_token_url: str | None = None
    qtsp_signature_request_path: str = "/signature-requests"
    qtsp_signature_result_path_template: str = "/signature-requests/{transaction_id}"
    qtsp_transaction_id_field: str = "id"
    qtsp_redirect_url_field: str = "redirect_url"
    qtsp_signed_document_field: str = "signed_document"
    qtsp_status_field: str = "status"
    qtsp_completed_status: str = "COMPLETED"
    qtsp_mock_mode: bool = True
    qtsp_callback_url: str = "http://127.0.0.1:8106/signature/qes/callback"

    fea_rp_id: str = "localhost"
    fea_rp_origin: str = "http://localhost:5173"
    pades_tsa_url: str | None = None
    artifacts_dir: str = "./artifacts"


settings = Settings()
