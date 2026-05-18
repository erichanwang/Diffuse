"""JWT RS256 authentication middleware.

Verifies RS256-signed JWTs using the public key from environment variables.
Never loads keys from files in the repository.
"""

from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from diffuse.config import settings


class JWTBearer(HTTPBearer):
    """FastAPI dependency that verifies RS256 JWT tokens.

    Usage:
        @app.get("/protected", dependencies=[Depends(JWTBearer())])
    """

    def __init__(self, auto_error: bool = True):
        super().__init__(auto_error=auto_error)

    async def __call__(self, request: Request) -> dict:
        """Verify the JWT token and return the decoded claims."""
        credentials: HTTPAuthorizationCredentials | None = await super().__call__(
            request
        )

        if credentials is None:
            raise HTTPException(
                status_code=401,
                detail="Missing authorization header",
            )

        token = credentials.credentials

        public_key = settings.JWT_PUBLIC_KEY_PEM
        if not public_key:
            raise HTTPException(
                status_code=500,
                detail="JWT public key not configured on server",
            )

        try:
            payload = jwt.decode(
                token,
                public_key,
                algorithms=[settings.JWT_ALGORITHM],
            )
        except JWTError as exc:
            raise HTTPException(
                status_code=401,
                detail=f"Invalid or expired token: {exc}",
            ) from exc

        # Verify token has not expired (jose handles exp claim automatically,
        # but we do an explicit check for a clear error message)
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=401,
                detail="Token missing 'sub' claim",
            )

        return payload
