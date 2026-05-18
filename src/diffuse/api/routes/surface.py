"""GET /surface endpoint — retrieve stored solution surface data."""

import logging

from fastapi import APIRouter, Depends

from diffuse.api.auth import JWTBearer

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "/surface",
    dependencies=[Depends(JWTBearer())],
)
async def get_surface() -> dict:
    """Retrieve a stored solution surface.

    Placeholder for future surface storage/retrieval.
    Returns an empty surface for now (v1).
    """
    # In v2: retrieve from DB using a surface_id query parameter
    return {
        "status": "ok",
        "message": "Surface storage not yet implemented (v2)",
    }
