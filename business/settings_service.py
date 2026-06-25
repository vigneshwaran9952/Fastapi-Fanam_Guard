from sqlalchemy.orm import Session
from business.models import UserSettings
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # Guest system
    USAGE_FILE: str = "guest_usage.json"
    COOLDOWN_SECONDS: int = 3600
    COOLDOWN_HOURS: int = 1
    # AI
    GOOGLE_API_KEY: str = ""

    # Database
    DATABASE_URL: str = ""
    DB_NAME: str = ""
    DB_USER: str = ""
    DB_PASSWORD: str = ""
    DB_HOST: str = ""
    DB_PORT: str = ""

    # External services
    SERPAPI_KEY: str = ""
    YAGMAIL_USER: str = ""
    YAGMAIL_PASS: str = ""

    # Paths
    MEDIA_ROOT: str = "media"
    BASE_DIR: str = "."

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()


def save_settings(db: Session, data):

    existing = db.query(UserSettings).filter_by(email=data.email).first()

    if existing:
        existing.country = data.country
        existing.sector = data.sector
        existing.language = data.language
    else:
        existing = UserSettings(
            email=data.email,
            country=data.country,
            sector=data.sector,
            language=data.language
        )
        db.add(existing)

    db.commit()
    db.refresh(existing)

    return existing