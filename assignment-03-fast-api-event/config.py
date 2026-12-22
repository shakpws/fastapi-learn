"""Environment-based configuration. Never store real secrets in source code."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Connection and administrator authentication settings."""

    database_url: str
    admin_username: str
    admin_password_hash: str
    jwt_secret_key: str
    token_minutes: int = 30

    @classmethod
    def from_env(cls):
        """Read the local .env or operating-system environment variables."""
        load_dotenv()
        settings = cls(
            database_url=os.getenv("DATABASE_URL", ""),
            admin_username=os.getenv("ADMIN_USERNAME", ""),
            admin_password_hash=os.getenv("ADMIN_PASSWORD_HASH", ""),
            jwt_secret_key=os.getenv("JWT_SECRET_KEY", ""),
        )
        if not all((
            settings.database_url, settings.admin_username,
            settings.admin_password_hash, settings.jwt_secret_key,
        )):
            raise RuntimeError("Missing settings. Run python scripts/setup_env.py")
        if len(settings.jwt_secret_key) < 32:
            raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters")
        return settings
