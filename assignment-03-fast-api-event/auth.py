"""Password verification, JWT creation and protected-route dependency."""

from datetime import datetime, timedelta, timezone
from secrets import compare_digest

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from starlette.concurrency import run_in_threadpool

from config import Settings
from schemas import LoginRequest, TokenResponse

password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


def unauthorized(message: str = "Invalid or missing access token") -> HTTPException:
    """Return a consistent 401 response and an authentication challenge."""
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


async def login(data: LoginRequest, settings: Settings) -> TokenResponse:
    """Verify the configured administrator password and issue an expiring token."""
    # Verify even for a wrong username to reduce timing differences.
    valid_password = await run_in_threadpool(
        password_hash.verify, data.password, settings.admin_password_hash
    )
    valid_username = compare_digest(
        data.username.encode("utf-8"), settings.admin_username.encode("utf-8")
    )
    if not (valid_username and valid_password):
        raise unauthorized("Incorrect username or password")
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": settings.admin_username, "iat": now,
         "exp": now + timedelta(minutes=settings.token_minutes)},
        settings.jwt_secret_key, algorithm="HS256",
    )
    return TokenResponse(access_token=token)


async def require_admin(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
) -> str:
    """Accept a valid signed token for the configured administrator."""
    if credentials is None:
        raise unauthorized()
    settings = request.app.state.settings
    try:
        claims = jwt.decode(
            credentials.credentials, settings.jwt_secret_key, algorithms=["HS256"],
            options={"require": ["sub", "exp", "iat"]},
        )
        if claims["sub"] != settings.admin_username:
            raise unauthorized()
    except jwt.InvalidTokenError as exc:
        raise unauthorized() from exc
    return claims["sub"]
