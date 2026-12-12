from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ipl_auction"
    JWT_SECRET_KEY: str = "dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DEFAULT_STARTING_PURSE: int = 10000  # 100 Cr in Lakhs
    DEFAULT_MIN_SQUAD_SIZE: int = 15
    DEFAULT_MAX_SQUAD_SIZE: int = 25
    DEFAULT_MAX_OVERSEAS: int = 8
    DEFAULT_BID_TIMER: int = 20

    HOST_DISCONNECT_GRACE_SECONDS: int = 30
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


settings = Settings()
