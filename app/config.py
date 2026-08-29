"""Configuração via variáveis de ambiente — ARQUITETURA/FERRAMENTAS.md §12.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_chat_ids(valor: str) -> list[int]:
    return [int(v.strip()) for v in valor.split(",") if v.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""
    TELEGRAM_ALLOWED_CHAT_IDS: str = ""

    DATABASE_URL: str = ""
    ALEMBIC_DATABASE_URL: str = ""

    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    GROQ_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    SENTRY_DSN: str = ""
    JOB_TOKEN: str = ""
    TZ: str = "America/Sao_Paulo"

    STT_BACKEND: str = "groq"

    @property
    def allowed_chat_ids(self) -> list[int]:
        return _parse_chat_ids(self.TELEGRAM_ALLOWED_CHAT_IDS)


settings = Settings()
