"""FastAPI application entry point for the diffuse pricing engine.

Wires together:
  - CORS middleware (restricted origins from settings)
  - Audit logging middleware (structured JSON)
  - JWT-protected routes (/price, /greeks, /surface)
  - Health check and Prometheus metrics endpoints
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from diffuse.api.audit import AuditMiddleware
from diffuse.api.routes import greeks, price, surface
from diffuse.config import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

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
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health_check() -> dict:
    """Health check endpoint — no auth required."""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint — exposed by prometheus-fastapi-instrumentator."""
    pass  # Handled by Instrumentator
