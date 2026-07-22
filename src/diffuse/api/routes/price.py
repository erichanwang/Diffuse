"""POST /price endpoint — price an option via the heat equation solver."""

import logging

from fastapi import APIRouter, Depends

from diffuse.api.auth import JWTBearer
from diffuse.api.schemas import (
    GreeksResponse,
    PricingRequest,
    PricingResponse,
)
from diffuse.finance.greeks import _interpolate_u, compute_all_greeks
from diffuse.finance.payoffs import (
    american_put_apply_constraint,
    european_call_ic,
    european_put_ic,
)
from diffuse.finance.transform import (
    bs_to_heat_params,
    spot_to_x,
    time_to_tau,
    u_to_price,
)
from diffuse.solver.boundary import DirichletBC, NeumannBC
from diffuse.solver.grid import UniformGrid
from diffuse.solver.solver import HeatSolver

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/price",
    response_model=PricingResponse,
    dependencies=[Depends(JWTBearer())],
)
async def price_option(request: PricingRequest) -> PricingResponse:
    """Price an option using the heat equation PDE solver.

    Accepts European calls/puts, American puts, and barrier options.
    Returns price plus all five Greeks.
    """
    try:
        # Build transform parameters
        params = bs_to_heat_params(
            strike=request.K,
            r=request.r,
            q=request.q,
            sigma=request.sigma,
            maturity=request.T,
        )

        # Set up spatial grid in log-moneyness space
        # IMPORTANT: grid operates in tau space, not calendar time
        tau_max = (request.sigma ** 2) * request.T / 2.0
        x_range = 6.0
        grid = UniformGrid(
            x_min=-x_range,
            x_max=x_range,
            n_x=request.N_x,
            maturity=tau_max,
            n_t=request.N_t,
        )

        # Select initial condition based on option type
        if request.option_type == "european_call":
            u0 = european_call_ic(grid.x_nodes, params)
            use_american = False
        elif request.option_type == "european_put":
            u0 = european_put_ic(grid.x_nodes, params)
            use_american = False
        elif request.option_type == "american_put":
            u0 = european_put_ic(grid.x_nodes, params)
            use_american = True
        elif request.option_type in ("barrier_call", "barrier_put"):
            u0 = european_call_ic(grid.x_nodes, params)
            use_american = False
        else:
            raise ValueError(f"Unsupported option type: {request.option_type}")

        # Set up boundary conditions
        bc: DirichletBC | NeumannBC
        if request.option_type in ("barrier_call", "barrier_put"):
            bc = DirichletBC(lambda tau: 0.0, lambda tau: 0.0)
        else:
            bc = NeumannBC()

        # Solve
        solver = HeatSolver(grid, scheme=request.scheme, bc=bc)
        u_grid = solver.solve(u0)

        # Apply American constraint if needed
        if use_american:
            for t_idx in range(1, grid.N_t + 1):
                tau = grid.t_nodes[t_idx]
                u_grid[t_idx, :] = american_put_apply_constraint(
                    u_grid[t_idx, :], grid.x_nodes, tau, params
                )

        # Extract price at S0 via linear interpolation
        x0 = spot_to_x(request.S0, request.K)
        u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
        tau0 = time_to_tau(0.0, request.T, request.sigma)
        price = float(u_to_price(u_interp, x0, tau0, params))

        # Compute Greeks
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

        courant = solver.courant_number

        return PricingResponse(
            price=round(price, 10),
            greeks=GreeksResponse(**greeks),
            scheme_used=request.scheme,
            courant_number=round(courant, 6),
        )

    except ValueError:
        logger.error("Solver error", exc_info=True)
        raise
    except Exception as e:
        logger.error("Unexpected error in pricing", exc_info=True)
        raise ValueError(f"Pricing failed: {e}") from e
