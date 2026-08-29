"""Configuração via variáveis de ambiente — ARQUITETURA/FERRAMENTAS.md §12.
"""
from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_chat_ids(valor: str) -> list[int]:
    return [int(v.strip()) for v in valor.split(",") if v.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator(
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_WEBHOOK_SECRET",
        "TELEGRAM_ALLOWED_CHAT_IDS",
        "DATABASE_URL",
        "ALEMBIC_DATABASE_URL",
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
        "GROQ_API_KEY",
        "ANTHROPIC_API_KEY",
        "SENTRY_DSN",
        "JOB_TOKEN",
        "TZ",
        "STT_BACKEND",
        mode="before",
    )
    @classmethod
    def _sem_espacos_nas_pontas(cls, v: str) -> str:
        """Colar valores em painéis web (Render, etc.) às vezes inclui uma
        quebra de linha ou espaço extra no final — isso quebra chamadas de
        API que usam o valor numa URL. Remove espaços/quebras nas pontas."""
        return v.strip() if isinstance(v, str) else v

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
