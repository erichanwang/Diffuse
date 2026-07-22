"""POST /greeks endpoint — compute Greeks for an option."""

import logging

from fastapi import APIRouter, Depends

from diffuse.api.auth import JWTBearer
from diffuse.api.schemas import GreeksResponse, PricingRequest
from diffuse.finance.greeks import compute_all_greeks

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/greeks",
    response_model=GreeksResponse,
    dependencies=[Depends(JWTBearer())],
)
async def compute_greeks(request: PricingRequest) -> GreeksResponse:
    """Compute all five Greeks for an option.

    Uses finite-difference methods on the heat-equation solution grid.
    """
    try:
        greeks = compute_all_greeks(
            spot=request.S0,
            strike=request.K,
            r=request.r,
            q=request.q,
            sigma=request.sigma,
            maturity=request.T,
            n_x=request.N_x,
            n_t=request.N_t,
        )
        return GreeksResponse(**greeks)
    except ValueError:
        raise
    except Exception as e:
        logger.error("Error computing Greeks", exc_info=True)
        raise ValueError(f"Greeks computation failed: {e}") from e
