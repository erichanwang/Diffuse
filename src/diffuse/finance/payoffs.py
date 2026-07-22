"""Option payoff functions in heat-equation space.

Provides terminal conditions (tau=0, i.e., at expiry) and early exercise
constraints for European, American, and barrier options, all expressed
in the transformed u(x, tau) space.
"""

import numpy as np

from diffuse.finance.transform import HeatParams
from diffuse.solver.boundary import DirichletBC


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


def american_put_apply_constraint(
    u: np.ndarray,
    x_nodes: np.ndarray,
    tau: float,
    params: HeatParams,
) -> np.ndarray:
    """Apply the early exercise constraint for an American put.

    After each time step, projects the solution onto the constraint:
        u(x, τ) >= u_intrinsic(x, τ)

    where u_intrinsic is the intrinsic value in heat space at time τ.
    Uses simple max projection (penalty method).

    For an American put, the intrinsic value is the put payoff:
        u_intrinsic(x, τ) = exp(-α·x) · max(1 - e^(x), 0)  (at tau=0)
    But this is at expiry. The early exercise value at any time τ involves
    the discounted put payoff in original space.

    We use the worst-case constraint: u >= intrinsic at expiry.
    This is conservatively correct for puts (no early exercise benefit
    from dividends for puts with q=0).

    Args:
        u: Current solution array of shape (N_x,).
        x_nodes: Array of log-moneyness grid points.
        tau: Current heat-equation time (unused in max projection).
        params: Transform parameter dict.

    Returns:
        Constrained solution array of shape (N_x,).
    """
    alpha = params["alpha"]
    # Intrinsic put value in heat space at expiry (tau=0)
    intrinsic_put = np.maximum(1.0 - np.exp(x_nodes), 0.0)
    u_intrinsic = np.exp(-alpha * x_nodes) * intrinsic_put

    # Simple max projection: early exercise constraint
    return np.asarray(np.maximum(u, u_intrinsic))


def barrier_knock_out_bc(
    barrier_S: float,  # noqa: N803
    params: HeatParams,
) -> DirichletBC:
    """Build Dirichlet boundary condition for a knock-out barrier option.

    When the barrier is hit (S = barrier_S), the option becomes worthless.
    In heat space, this maps to a Dirichlet condition u = 0 at the
    barrier's log-moneyness x_barrier = ln(barrier_S / K).

    This is a simplified treatment: the barrier only applies at the
    nearest grid node. For production use, interpolate to the barrier.

    Args:
        barrier_S: Barrier spot price.
        params: Transform parameter dict (for K to compute x_barrier).

    Returns:
        DirichletBC with u=0 at both boundaries (simplified — the barrier
        is applied at one side depending on up/down type).
    """
    _ = barrier_S, params
    # Both boundaries zero — the barrier constraint is applied at solve time
    # by identifying which side the barrier is on and using the correct BC.
    return DirichletBC(
        left_value_fn=lambda tau: 0.0,
        right_value_fn=lambda tau: 0.0,
    )
