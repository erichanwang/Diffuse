"""Pydantic v2 request and response models for the diffuse API."""

import math
import uuid
from typing import Literal

from pydantic import BaseModel, Field, model_validator

OptionType = Literal[
    "european_call",
    "european_put",
    "american_put",
    "barrier_call",
    "barrier_put",
]

SchemeType = Literal["cn", "ftcs", "btcs"]


class PricingRequest(BaseModel):
    """Request model for POST /price."""

    option_type: OptionType = Field(
        ..., description="Type of option to price"
    )
    S0: float = Field(..., gt=0, description="Spot price")
    K: float = Field(..., gt=0, description="Strike price")
    r: float = Field(..., ge=-0.1, le=0.5, description="Risk-free rate")
    q: float = Field(0.0, ge=0.0, le=0.5, description="Dividend yield")
    sigma: float = Field(..., gt=0, le=5.0, description="Volatility")
    T: float = Field(..., gt=0, le=50.0, description="Time to expiry (years)")
    scheme: SchemeType = Field("cn", description="Numerical scheme")
    N_x: int = Field(500, ge=50, le=5000, description="Spatial grid points")
    N_t: int = Field(500, ge=50, le=5000, description="Time steps")

    @model_validator(mode="after")
    def reject_nan_inf(self) -> "PricingRequest":
        """Validate no NaN or Inf values in any float field."""
        for field_name, value in self.__dict__.items():
            if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                raise ValueError(f"Field '{field_name}' must not be NaN or Inf")
        return self


class GreeksResponse(BaseModel):
    """Greek values for an option."""

    delta: float
    gamma: float
    theta: float
    vega: float
    rho: float


class PricingResponse(BaseModel):
    """Response model for POST /price."""

    price: float
    greeks: GreeksResponse
    scheme_used: str
    courant_number: float
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
