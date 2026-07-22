"""POST /surface endpoint — compute option price surface across strikes and maturities."""

import logging

import numpy as np
from fastapi import APIRouter, Depends

from diffuse.api.auth import JWTBearer
from diffuse.api.schemas import (
    SurfacePoint,
    SurfaceRequest,
    SurfaceResponse,
)
from diffuse.finance.greeks import _interpolate_u
from diffuse.finance.payoffs import european_call_ic, european_put_ic
from diffuse.finance.transform import (
    bs_to_heat_params,
    spot_to_x,
    time_to_tau,
    u_to_price,
)
from diffuse.solver.boundary import NeumannBC
from diffuse.solver.grid import UniformGrid
from diffuse.solver.solver import HeatSolver

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/surface",
    response_model=SurfaceResponse,
    dependencies=[Depends(JWTBearer())],
)
async def compute_surface(request: SurfaceRequest) -> SurfaceResponse:
    """Compute an option price surface across a grid of strikes and maturities.

    Returns a 2-D array of prices where each row is a maturity and each column
    is a strike, suitable for rendering as a heatmap or 3-D surface plot.
    """
    is_call = "call" in request.option_type and "put" not in request.option_type

    # Build strike and maturity grids
    strikes = np.linspace(request.K_min, request.K_max, request.K_steps).tolist()
    maturities = np.linspace(request.T_min, request.T_max, request.T_steps).tolist()

    points: list[SurfacePoint] = []

    for maturity in maturities:
        for strike in strikes:
            try:
                params = bs_to_heat_params(
                    strike=strike, r=request.r, q=request.q,
                    sigma=request.sigma, maturity=maturity,
                )
                tau_max = (request.sigma ** 2) * maturity / 2.0
                x_range = 6.0
                grid = UniformGrid(
                    x_min=-x_range, x_max=x_range,
                    n_x=request.N_x, maturity=tau_max, n_t=request.N_t,
                )

                if is_call:
                    u0 = european_call_ic(grid.x_nodes, params)
                else:
                    u0 = european_put_ic(grid.x_nodes, params)

                bc = NeumannBC()
                solver = HeatSolver(grid, scheme=request.scheme, bc=bc)
                u_grid = solver.solve(u0)

                x0 = spot_to_x(request.S0, strike)
                tau0 = time_to_tau(0.0, maturity, request.sigma)
                u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
                price = float(u_to_price(u_interp, x0, tau0, params))
            except Exception:
                price = None

            points.append(SurfacePoint(
                strike=round(strike, 2),
                maturity=round(maturity, 4),
                price=round(price, 6) if price is not None else None,
            ))

    return SurfaceResponse(
        strikes=[round(float(s), 2) for s in strikes],
        maturities=[round(float(t), 4) for t in maturities],
        points=points,
        option_type=request.option_type,
        S0=request.S0,
        sigma=request.sigma,
        r=request.r,
    )
