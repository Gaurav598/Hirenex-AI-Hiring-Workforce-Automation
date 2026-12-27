import os
from urllib.parse import urlparse

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_database_url() -> str:
    # Vercel serverless filesystem is read-only except /tmp
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/frontline.db"
    return "sqlite:///./frontline.db"


class Settings(BaseSettings):
    # Empty Vercel env rows become "" and must be ignored (esp. SMTP_PORT).
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        extra="ignore",
        env_ignore_empty=True,
    )

    hunar_api_key: str = ""
    hunar_api_base: str = "https://api.voice.hunar.ai"
    public_base_url: str = "http://localhost:8000"
    pdl_api_key: str = ""
    apollo_api_key: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_from: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    frontend_origin: str = "http://localhost:3000"
    database_url: str = _default_database_url()
    api_auth_token: str = ""
    hunar_webhook_secret: str = ""
    log_level: str = "INFO"

    def cors_origins(self) -> list[str]:
        origins: list[str] = []
        candidates = [
            self.frontend_origin.rstrip("/"),
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
        # Mirror localhost <-> 127.0.0.1 for custom local dev ports (e.g. 3001)
        parsed = urlparse(self.frontend_origin)
        if parsed.scheme in {"http", "https"} and parsed.hostname in {"localhost", "127.0.0.1"} and parsed.port:
            alt_host = "127.0.0.1" if parsed.hostname == "localhost" else "localhost"
            candidates.append(f"{parsed.scheme}://{alt_host}:{parsed.port}")
        for origin in candidates:
            if origin and origin not in origins:
                origins.append(origin)
        return origins


settings = Settings()
