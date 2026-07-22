"""Black-Scholes PDE ↔ heat equation change of variables.

The Black-Scholes PDE:
    ∂V/∂t + (r-q)S·∂V/∂S + σ²S²/2·∂²V/∂S² - rV = 0

reduces to the dimensionless heat equation:
    ∂u/∂τ = ∂²u/∂x²

via the change of variables:
    x = ln(S/K)
    τ = σ²(T - t) / 2
    V(S, t) = K · exp(α·x + β·τ) · u(x, τ)

where:
    α = ½ - (r - q) / σ²
    β = -(α² + 2(r - q) / σ²)
"""

from typing import overload

import numpy as np

type HeatParams = dict[str, float]


def bs_to_heat_params(
    K: float,  # noqa: N803
    r: float,
    q: float,
    sigma: float,
    T: float,  # noqa: N803
) -> HeatParams:
    """Compute the transform parameters mapping BS PDE to the heat equation.

    Args:
        K: Strike price.
        r: Risk-free interest rate (continuous).
        q: Continuous dividend yield.
        sigma: Volatility.
        T: Time to expiry in years.

    Returns:
        Dictionary with keys: alpha, beta, K, r, q, sigma, T.
    """
    k = 2.0 * (r - q) / (sigma ** 2)
    alpha = 0.5 - (r - q) / (sigma ** 2)
    beta = -(alpha ** 2 + 2.0 * r / (sigma ** 2))

    return {
        "alpha": alpha,
        "beta": beta,
        "k": k,
        "K": K,
        "r": r,
        "q": q,
        "sigma": sigma,
        "T": T,
    }


@overload
def spot_to_x(S: float, K: float) -> float: ...  # noqa: N803


@overload
def spot_to_x(S: np.ndarray, K: float) -> np.ndarray: ...  # noqa: N803


def spot_to_x(S: float | np.ndarray, K: float) -> float | np.ndarray:  # noqa: N803
    """Convert spot price to log-moneyness.

    x = ln(S / K)

    Args:
        S: Spot price (scalar or array).
        K: Strike price.

    Returns:
        Log-moneyness x (scalar or array).
    """
    result = np.log(S / K)
    return float(result) if np.isscalar(S) else np.asarray(result)


@overload
def time_to_tau(t: float, T: float, sigma: float) -> float: ...  # noqa: N803


@overload
def time_to_tau(t: np.ndarray, T: float, sigma: float) -> np.ndarray: ...  # noqa: N803


def time_to_tau(t: float | np.ndarray, T: float, sigma: float) -> float | np.ndarray:  # noqa: N803
    """Convert calendar time to heat-equation time.

    tau = sigma² · (T - t) / 2

    Args:
        t: Calendar time in years (scalar or array).
        T: Expiry time in years.
        sigma: Volatility.

    Returns:
        Heat-equation time tau (scalar or array).
    """
    result = (sigma ** 2) * (T - t) / 2.0
    return float(result) if np.isscalar(t) else np.asarray(result)


@overload
def u_to_price(
    u: float, x: float, tau: float, params: HeatParams
) -> float: ...


@overload
def u_to_price(
    u: np.ndarray, x: float | np.ndarray, tau: float, params: HeatParams
) -> np.ndarray: ...


def u_to_price(
    u: float | np.ndarray,
    x: float | np.ndarray,
    tau: float,
    params: HeatParams,
) -> float | np.ndarray:
    """Inverse transform: convert heat-equation solution u back to option price.

    V(S, t) = K · exp(α·x + β·τ) · u(x, τ)

    Args:
        u: Heat equation solution (scalar or array).
        x: Log-moneyness (scalar or array).
        tau: Heat-equation time.
        params: Transform parameter dict from bs_to_heat_params.

    Returns:
        Option price(s) in original (S, t) space.
    """
    alpha = params["alpha"]
    beta = params["beta"]
    strike = params["K"]
    result = strike * np.exp(alpha * x + beta * tau) * u
    return float(result) if np.isscalar(u) and np.isscalar(x) else np.asarray(result)


@overload
def price_to_u(
    C: float, x: float, tau: float, params: HeatParams  # noqa: N803
) -> float: ...


@overload
def price_to_u(
    C: np.ndarray,  # noqa: N803
    x: float | np.ndarray,
    tau: float,
    params: HeatParams,
) -> np.ndarray: ...


def price_to_u(
    C: float | np.ndarray,  # noqa: N803
    x: float | np.ndarray,
    tau: float,
    params: HeatParams,
) -> float | np.ndarray:
    """Forward transform: convert option price to heat-equation variable u.

    u(x, τ) = V(S, t) · exp(-α·x - β·τ) / K

    Args:
        C: Option price (scalar or array).
        x: Log-moneyness (scalar or array).
        tau: Heat-equation time.
        params: Transform parameter dict from bs_to_heat_params.

    Returns:
        Heat-equation variable u (scalar or array).
    """
    alpha = params["alpha"]
    beta = params["beta"]
    strike = params["K"]
    result = C * np.exp(-alpha * x - beta * tau) / strike
    return float(result) if np.isscalar(C) and np.isscalar(x) else np.asarray(result)
