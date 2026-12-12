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

    # Room rules the host can choose from. All money is in Lakhs (100 L = 1 Cr).
    DEFAULT_STARTING_PURSE: int = 12000  # 120 Cr
    MIN_STARTING_PURSE: int = 5000  # 50 Cr
    MAX_STARTING_PURSE: int = 20000  # 200 Cr
    STARTING_PURSE_STEP: int = 50  # 0.5 Cr

    DEFAULT_MIN_SQUAD_SIZE: int = 18
    MIN_MIN_SQUAD_SIZE: int = 11
    MAX_MIN_SQUAD_SIZE: int = 18

    DEFAULT_MAX_SQUAD_SIZE: int = 25
    MAX_MAX_SQUAD_SIZE: int = 25  # lowest allowed value is the room's min squad size

    DEFAULT_MAX_OVERSEAS: int = 8
    MIN_MAX_OVERSEAS: int = 4
    MAX_MAX_OVERSEAS: int = 8

    DEFAULT_BID_TIMER: int = 20
    MIN_BID_TIMER: int = 10
    MAX_BID_TIMER: int = 60

    MIN_TEAMS_TO_START: int = 2
    MAX_TEAMS_PER_ROOM: int = 10
    FRANCHISE_CODES: list[str] = ["CSK", "MI", "GT", "RCB", "SRH", "KKR", "DC", "PBKS", "LSG", "RR"]

    HOST_DISCONNECT_GRACE_SECONDS: int = 30
    # A team offline this long stops holding up a lot: it no longer counts as a
    # possible bidder, so a player is sold or unsold as soon as everyone online is done.
    OFFLINE_GRACE_SECONDS: int = 5
    # Gap between a SOLD/UNSOLD result and the next player, so the result shows
    # on every screen first and late clicks can't land on the next player.
    RESULT_PAUSE_SECONDS: float = 2.0
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


settings = Settings()
