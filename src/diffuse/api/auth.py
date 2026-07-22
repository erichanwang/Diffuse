"""JWT RS256 authentication middleware.

Verifies RS256-signed JWTs using the public key from environment variables.
Never loads keys from files in the repository.
"""

from typing import Any, cast

from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from diffuse.config import settings


class JWTVerificationError(Exception):
    """Raised when JWT verification fails, for both HTTP and WebSocket contexts."""

    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.status_code = status_code


def _verify_token(token: str) -> dict[str, Any]:
    """Verify a raw JWT token string and return decoded claims.

    Used by both HTTP middleware and WebSocket endpoints.
    Raises JWTVerificationError on failure so callers can convert to
    their own error format (HTTPException for REST, close code for WS).
    """
    public_key = settings.JWT_PUBLIC_KEY_PEM
    if not public_key:
        raise JWTVerificationError(
            "JWT public key not configured on server",
            status_code=500,
        )
    try:
        payload = jwt.decode(token, public_key, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise JWTVerificationError(
            f"Invalid or expired token: {exc}",
            status_code=401,
        ) from exc
    user_id = payload.get("sub")
    if user_id is None:
        raise JWTVerificationError(
            "Token missing 'sub' claim",
            status_code=401,
        )
    return cast(dict[str, Any], payload)


class JWTBearer(HTTPBearer):
    """FastAPI dependency that verifies RS256 JWT tokens.

    Usage:
        @app.get("/protected", dependencies=[Depends(JWTBearer())])
    """

    def __init__(self, auto_error: bool = True):
        super().__init__(auto_error=auto_error)

    async def __call__(
        self, request: Request
    ) -> HTTPAuthorizationCredentials | None:
        """Verify the JWT token and return its bearer credentials."""
        credentials = await super().__call__(request)

        if credentials is None:
            raise HTTPException(
                status_code=401,
                detail="Missing authorization header",
            )

        token = credentials.credentials
        try:
            _verify_token(token)
        except JWTVerificationError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=str(exc),
            ) from exc
        return credentials
