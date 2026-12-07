from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_JWT_SECRET = "dev-only-secret-change-me-before-production-32bytes+"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "安心保 Agent Service"
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8001
    log_level: str = "INFO"

    database_url: str = Field(
        default="postgresql+asyncpg://insurance:insurance123@127.0.0.1:5432/insurance"
    )

    mineru_token: str = ""
    mineru_enabled: bool = True
    rag_markdown_rewrite: bool = True
    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_native_base_url: str = "https://dashscope.aliyuncs.com/api/v1"
    dashscope_model: str = "deepseek-v4.1-flash-1017"

    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_cookie: str = "access_token"
    access_token_expire_minutes: int = 60 * 24
    cookie_secure: bool = False
    cookie_samesite: str = "lax"

    csrf_cookie_name: str = "csrf_token"
    csrf_header_name: str = "X-CSRF-Token"
    csrf_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    register_max_per_hour: int = 5
    chat_requests_per_minute: int = 20
    chat_requests_per_day: int = 500
    password_hash_concurrency: int = 4
    llm_timeout_seconds: float = 60.0
    trust_proxy_headers: bool = False

    redis_url: str = ""

    milvus_host: str = "127.0.0.1"
    milvus_port: int = 19530

    @model_validator(mode="after")
    def reject_default_jwt_secret_in_production(self) -> "Settings":
        if self.app_env == "production" and self.jwt_secret == DEFAULT_JWT_SECRET:
            raise ValueError(
                "生产环境（APP_ENV=production）必须通过环境变量配置强随机 JWT_SECRET"
            )
        return self

    @computed_field
    @property
    def milvus_url(self) -> str:
        return f"http://{self.milvus_host}:{self.milvus_port}"

    @computed_field
    @property
    def checkpoint_url(self) -> str:
        parts = urlsplit(self.database_url)
        credentials = ""
        if parts.username:
            user = quote(parts.username, safe="")
            password = quote(parts.password or "", safe="")
            credentials = f"{user}:{password}@"
        host = parts.hostname or "localhost"
        port = f":{parts.port}" if parts.port else ""
        return urlunsplit(("postgresql", f"{credentials}{host}{port}", parts.path, "", ""))


settings = Settings()
