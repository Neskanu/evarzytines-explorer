import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

class Settings(BaseSettings):
    PROJECT_NAME: str = "E-Varžytynės Explorer"
    DATABASE_PATH: Path = DATA_DIR / "auctions.db"
    NOMINATIM_USER_AGENT: str = "evarzytines-modern-explorer/1.0"
    SCRAPE_INTERVAL_HOURS: int = 6

    CARTO_API_KEY: str = ""
    VITE_CARTO_API_KEY: str = ""

    class Config:
        env_file = BASE_DIR.parent / ".env"
        extra = "ignore"

settings = Settings()
