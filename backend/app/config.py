import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
from pydantic import field_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "CreatorOS AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./creatoros.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    SECRET_KEY: str = "change-me-in-production-please"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ALGORITHM: str = "HS256"

    CORS_ORIGINS: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://tauri.localhost,https://tauri.localhost,tauri://localhost,"
        "http://localhost,capacitor://localhost"
    )
    RATE_LIMIT_PER_MINUTE: int = 120
    # Desktop app sign-in without a login form. Loopback clients only. Always off in production.
    ALLOW_LOCAL_AUTO_LOGIN: bool = True

    WORKSPACE_DEFAULT_NAME: str = "Default Workspace"

    # Optional / integration
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GITHUB_TOKEN: str = ""
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "http://localhost:3000"
    OTEL_ENABLED: bool = False
    S3_ENDPOINT: str = ""
    S3_BUCKET: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() in ("production", "prod")

    def validate_for_startup(self) -> List[str]:
        """Return list of configuration errors. Empty means OK."""
        errors: List[str] = []
        if self.is_production:
            if self.DEBUG:
                errors.append("DEBUG must be false in production")
            if self.SECRET_KEY in ("change-me-in-production-please", "change-me-in-production", ""):
                errors.append("SECRET_KEY must be set to a strong value in production")
            if len(self.SECRET_KEY) < 32:
                errors.append("SECRET_KEY must be at least 32 characters in production")
            if "sqlite" in self.DATABASE_URL.lower():
                errors.append("DATABASE_URL must point to PostgreSQL in production")
            if not self.cors_origins_list:
                errors.append("CORS_ORIGINS must be configured in production")
            if "*" in self.CORS_ORIGINS:
                errors.append("CORS_ORIGINS must not contain wildcard in production")
            if self.ALLOW_LOCAL_AUTO_LOGIN:
                errors.append("ALLOW_LOCAL_AUTO_LOGIN must be false in production")
        return errors


settings = Settings()
startup_errors = settings.validate_for_startup()
if startup_errors and settings.is_production:
    raise RuntimeError("Invalid production configuration: " + "; ".join(startup_errors))
