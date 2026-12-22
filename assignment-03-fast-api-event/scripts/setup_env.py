"""Generate a local, git-ignored .env with a password hash and JWT secret."""

from getpass import getpass
from pathlib import Path
from secrets import token_urlsafe

from dotenv import set_key
from pwdlib import PasswordHash


def main():
    """Prompt for connection details and an administrator password."""
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.exists():
        print(".env already exists. Edit it manually or remove it before restarting.")
        return
    database = input("PostgreSQL async URL: ").strip()
    test_database = input("Separate test database async URL (optional): ").strip()
    username = input("Admin username [admin]: ").strip() or "admin"
    password = getpass("Admin password (at least 12 characters): ")
    if len(password) < 12 or not database.startswith("postgresql+asyncpg://"):
        raise SystemExit("Please use a valid PostgreSQL URL and a longer password.")
    if test_database and not test_database.startswith("postgresql+asyncpg://"):
        raise SystemExit("Test database must also use postgresql+asyncpg://")
    values = {
        "DATABASE_URL": database, "TEST_DATABASE_URL": test_database,
        "ADMIN_USERNAME": username,
        "ADMIN_PASSWORD_HASH": PasswordHash.recommended().hash(password),
        "JWT_SECRET_KEY": token_urlsafe(48),
    }
    path.touch(mode=0o600)
    for key, value in values.items():
        set_key(str(path), key, value)
    print("Created .env. Keep this file private.")


if __name__ == "__main__":
    main()
