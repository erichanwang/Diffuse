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

import numpy as np


def bs_to_heat_params(
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
) -> dict:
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


def spot_to_x(S: float | np.ndarray, K: float) -> float | np.ndarray:
    """Convert spot price to log-moneyness.

    x = ln(S / K)

    Args:
        S: Spot price (scalar or array).
        K: Strike price.

    Returns:
        Log-moneyness x (scalar or array).
    """
    return np.log(S / K)


def time_to_tau(t: float | np.ndarray, T: float, sigma: float) -> float | np.ndarray:
    """Convert calendar time to heat-equation time.

    tau = sigma² · (T - t) / 2

    Args:
        t: Calendar time in years (scalar or array).
        T: Expiry time in years.
        sigma: Volatility.

    Returns:
        Heat-equation time tau (scalar or array).
    """
    return (sigma ** 2) * (T - t) / 2.0


def u_to_price(
    u: np.ndarray,
    x: float | np.ndarray,
    tau: float,
    params: dict,
) -> np.ndarray:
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
    K = params["K"]
    return K * np.exp(alpha * x + beta * tau) * u


def price_to_u(
    C: float | np.ndarray,
    x: float | np.ndarray,
    tau: float,
    params: dict,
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
    K = params["K"]
    return C * np.exp(-alpha * x - beta * tau) / K
