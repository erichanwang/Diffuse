"""FastAPI application entry point for the diffuse pricing engine.

Wires together:
  - CORS middleware (restricted origins from settings)
  - Audit logging middleware (structured JSON)
  - JWT-protected routes (/price, /greeks, /surface)
  - WebSocket endpoint for live pricing streams
  - Health check and Prometheus metrics endpoints
"""

import asyncio
import json
import logging
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from diffuse.api.audit import AuditMiddleware
from diffuse.api.routes import greeks, price, surface
from diffuse.api.schemas import PricingRequest
from diffuse.config import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

logger = logging.getLogger("diffuse.ws")

# Create FastAPI app
app = FastAPI(
    title="diffuse",
    version="1.0.0",
    description="Quantitative finance engine — heat equation PDE-based option pricing",
)

# ---------------------------------------------------------------------------
# Middleware (order matters: outermost first)
# ---------------------------------------------------------------------------

# Audit logging — runs on every request
app.add_middleware(AuditMiddleware)

# CORS — restrict to known origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# ---------------------------------------------------------------------------
# Prometheus metrics
# ---------------------------------------------------------------------------

Instrumentator().instrument(app).expose(app)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(price.router)
app.include_router(greeks.router)
app.include_router(surface.router)


# ---------------------------------------------------------------------------
# WebSocket endpoint — live pricing stream
# ---------------------------------------------------------------------------

@app.websocket("/ws/price")
async def websocket_price(ws: WebSocket, token: str = "") -> None:
    """WebSocket endpoint for live option pricing.

    Connect with: ws://host:8000/ws/price?token=<jwt>

    Client sends JSON pricing requests. Server responds with pricing results.

    Message format (client → server):
        {"S0": 100, "K": 100, "sigma": 0.2, "T": 1.0, ...}

    Message format (server → client):
        {"type": "price", "data": {...PricingResponse...}}
        {"type": "error", "message": "..."}
        {"type": "connected", "message": "WebSocket connected"}
    """
    # Verify JWT token from query param
    from diffuse.api.auth import JWTVerificationError, _verify_token
    try:
        _verify_token(token)
    except JWTVerificationError as e:
        await ws.close(code=4001, reason=str(e))
        return

    await ws.accept()
    await ws.send_json({"type": "connected", "message": "WebSocket connected"})

    # Import here to avoid circular imports at module level
    from diffuse.finance.greeks import (
        _interpolate_u,
        compute_all_greeks,
    )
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

    def _price_single(req: PricingRequest) -> dict[str, Any]:
        """Price a single option and return the response dict."""
        params = bs_to_heat_params(
            strike=req.K, r=req.r, q=req.q, sigma=req.sigma, maturity=req.T,
        )
        tau_max = (req.sigma ** 2) * req.T / 2.0
        x_range = 6.0
        grid = UniformGrid(
            x_min=-x_range, x_max=x_range,
            n_x=req.N_x, maturity=tau_max, n_t=req.N_t,
        )

        if req.option_type == "european_call":
            u0 = european_call_ic(grid.x_nodes, params)
            use_american = False
        elif req.option_type == "european_put":
            u0 = european_put_ic(grid.x_nodes, params)
            use_american = False
        elif req.option_type == "american_put":
            u0 = european_put_ic(grid.x_nodes, params)
            use_american = True
        elif req.option_type in ("barrier_call", "barrier_put"):
            u0 = european_call_ic(grid.x_nodes, params)
            use_american = False
        else:
            raise ValueError(f"Unsupported option type: {req.option_type}")

        bc: DirichletBC | NeumannBC
        if req.option_type in ("barrier_call", "barrier_put"):
            bc = DirichletBC(lambda tau: 0.0, lambda tau: 0.0)
        else:
            bc = NeumannBC()

        solver = HeatSolver(grid, scheme=req.scheme, bc=bc)
        u_grid = solver.solve(u0)

        if use_american:
            for t_idx in range(1, grid.N_t + 1):
                tau_val = grid.t_nodes[t_idx]
                u_grid[t_idx, :] = american_put_apply_constraint(
                    u_grid[t_idx, :], grid.x_nodes, tau_val, params,
                )

        x0 = spot_to_x(req.S0, req.K)
        tau0 = time_to_tau(0.0, req.T, req.sigma)
        u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
        price = float(u_to_price(u_interp, x0, tau0, params))

        greeks = compute_all_greeks(
            spot=req.S0, strike=req.K, r=req.r, q=req.q,
            sigma=req.sigma, maturity=req.T, n_x=req.N_x, n_t=req.N_t,
        )

        import uuid
        return {
            "price": round(price, 10),
            "greeks": {
                "delta": round(greeks["delta"], 10),
                "gamma": round(greeks["gamma"], 10),
                "theta": round(greeks["theta"], 10),
                "vega": round(greeks["vega"], 10),
                "rho": round(greeks["rho"], 10),
            },
            "scheme_used": req.scheme,
            "courant_number": round(solver.courant_number, 6),
            "request_id": str(uuid.uuid4()),
        }

    try:
        while True:
            raw = await ws.receive_text()
            req_dict: dict[str, Any] = json.loads(raw)
            req = PricingRequest(**req_dict)

            try:
                result = await asyncio.to_thread(_price_single, req)
                await ws.send_json({"type": "price", "data": result})
            except Exception as e:
                await ws.send_json({"type": "error", "message": str(e)})
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error("WebSocket error: %s", e)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint — no auth required."""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/metrics")
async def metrics() -> None:
    """Prometheus metrics endpoint — exposed by prometheus-fastapi-instrumentator."""
    pass  # Handled by Instrumentator
