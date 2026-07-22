"""Option payoff functions in heat-equation space.

Provides terminal conditions (tau=0, i.e., at expiry) for European options
in the transformed u(x, tau) space.
"""

import numpy as np

from diffuse.finance.transform import HeatParams


def european_call_ic(x_nodes: np.ndarray, params: HeatParams) -> np.ndarray:
    """Terminal condition for a European call option in heat space.

    At expiry (tau=0, t=T):
        V_C(S, T) = max(S - K, 0) = K · max(e^x - 1, 0)

    Transformed to heat space:
        u(x, 0) = exp(-α·x) · max(e^x - 1, 0)

    Args:
        x_nodes: Array of log-moneyness grid points.
        params: Transform parameter dict from bs_to_heat_params.

    Returns:
        Initial condition array u(x, 0) of shape (N_x,).
    """
    alpha = params["alpha"]
    intrinsic = np.maximum(np.exp(x_nodes) - 1.0, 0.0)
    return np.asarray(np.exp(-alpha * x_nodes) * intrinsic)


def european_put_ic(x_nodes: np.ndarray, params: HeatParams) -> np.ndarray:
    """Terminal condition for a European put option in heat space.

    At expiry (tau=0, t=T):
        V_P(S, T) = max(K - S, 0) = K · max(1 - e^x, 0)

    Transformed to heat space:
        u(x, 0) = exp(-α·x) · max(1 - e^x, 0)

    Args:
        x_nodes: Array of log-moneyness grid points.
        params: Transform parameter dict from bs_to_heat_params.

    Returns:
        Initial condition array u(x, 0) of shape (N_x,).
    """
    alpha = params["alpha"]
    intrinsic = np.maximum(1.0 - np.exp(x_nodes), 0.0)
    return np.asarray(np.exp(-alpha * x_nodes) * intrinsic)
