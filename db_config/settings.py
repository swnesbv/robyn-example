from pydantic import BaseModel, model_validator
from decouple import config

from config.settings import BASE_DIR


class Settings(BaseModel):
    PROJECT_TITLE: str = "Robyn example"
    PROJECT_VERSION: str = "1.0.0"

    USE_SQLITE_DB: bool = config("USE_SQLITE_DB", default=True, cast=bool)
    SQLITE_PATH: str = config("SQLITE_PATH", default="db.sqlite3")

    POSTGRES_USER: str = config("POSTGRES_USER", default="postgres")
    POSTGRES_PASSWORD: str = config("POSTGRES_PASSWORD", default="postgres")
    POSTGRES_SERVER: str = config("POSTGRES_SERVER", default="localhost")
    POSTGRES_PORT: str = config("POSTGRES_PORT", default="5432")
    POSTGRES_DB: str = config("POSTGRES_DB", default="robyn_example")

    # можно задать готовый DSN; иначе собирается ниже
    DATABASE_URL: str = config("DATABASE_URL", default="")

    MAIL_HOST: str = config("MAIL_HOST", default="smtp.gmail.com")
    MAIL_PORT: int = config("MAIL_PORT", default=587, cast=int)
    FROM: str = config("FROM", default="user@example.com")
    MAIL_PASSWORD: str = config("MAIL_PASSWORD", default="")
    TO_MAIL: str = config("TO_MAIL", default="user@example.com")

    SECRET_KEY: str = config("SECRET", default="change-me-in-production")
    ALGORITHM: str = "HS256"
    JWT_ALGORITHM: str = config("JWT_ALGORITHM", default="HS256")

    DEBUG: bool = config("DEBUG", default=True, cast=bool)
    ALLOWED_HOSTS: str = config("ALLOWED_HOSTS", default="*")

    EMAIL_TOKEN_EXPIRY_MINUTES: int = 120
    AUTH_COOKIE_MAX_AGE: int = 7 * 24 * 60 * 60  # секунд, срок жизни cookie "visited"

    UPLOAD_FOLDER: str = config("UPLOAD_FOLDER", default="static/upload")

    TIME_HM: str = "%H:%M"
    TIME_FORMAT: str = "%H:%M:%S"
    DATETIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    DATE_TIME: str = "%Y-%m-%d:%H:%M"
    DATE: str = "%Y-%m-%d"
    DATE_T: str = "%Y-%m-%dT%H:%M"
    DATE_TS: str = "%Y-%m-%dT%H:%M:%S"
    DATE_POINT: str = "%d.%m.%Y"
    DATE_L: str = "%Y-%m-%dT%H-%M"

    @model_validator(mode="after")
    def _build_database_url(self) -> "Settings":
        if not self.DATABASE_URL:
            if self.USE_SQLITE_DB:
                self.DATABASE_URL = f"sqlite+aiosqlite:///{BASE_DIR / self.SQLITE_PATH}"
            else:
                self.DATABASE_URL = (
                    f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
                    f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
                )
        return self


settings = Settings()