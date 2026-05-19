"""Greeks computation from heat equation solution grid.

Computes Delta, Gamma, Theta, Vega, and Rho from the full solution
history u[t_idx, x_idx] using finite differences on the grid and
bump-and-revalue methods where appropriate.
"""

from typing import Any

import numpy as np

from diffuse.finance.payoffs import european_call_ic
from diffuse.finance.transform import (
    bs_to_heat_params,
    spot_to_x,
    time_to_tau,
    u_to_price,
)
from diffuse.solver.boundary import NeumannBC
from diffuse.solver.grid import UniformGrid
from diffuse.solver.solver import HeatSolver


def delta(
    u_grid: np.ndarray,
    grid: UniformGrid,
    params: dict,
    S0: float,
) -> float:
    """Compute Delta = dC/dS at S0 from the solution grid.

    Uses central finite difference with small S-space perturbation.

    Args:
        u_grid: Full solution array of shape (N_t+1, N_x).
        grid: The UniformGrid used for the solve.
        params: Transform parameter dict.
        S0: Spot price.

    Returns:
        Delta (dC/dS).
    """
    h = S0 * 0.02  # 2% perturbation in S
    S_plus = S0 + h
    S_minus = S0 - h

    C_plus = _price_at_S(u_grid, grid, params, S_plus)
    C_minus = _price_at_S(u_grid, grid, params, S_minus)

    return (C_plus - C_minus) / (2.0 * h)


def gamma(
    u_grid: np.ndarray,
    grid: UniformGrid,
    params: dict,
    S0: float,
) -> float:
    """Compute Gamma = d²C/dS² at S0 from the solution grid.

    Uses central finite difference with small S-space perturbation.

    Args:
        u_grid: Full solution array of shape (N_t+1, N_x).
        grid: The UniformGrid used for the solve.
        params: Transform parameter dict.
        S0: Spot price.

    Returns:
        Gamma (d²C/dS²).
    """
    h = S0 * 0.05  # 5% perturbation in S
    S_plus = S0 + h
    S_minus = S0 - h

    C_plus = _price_at_S(u_grid, grid, params, S_plus)
    C0 = _price_at_S(u_grid, grid, params, S0)
    C_minus = _price_at_S(u_grid, grid, params, S_minus)

    return (C_plus - 2.0 * C0 + C_minus) / (h ** 2)


def theta(
    u_grid: np.ndarray,
    grid: UniformGrid,
    params: dict,
    S0: float,
) -> float:
    """Compute Theta = dC/dt at t=0 from the solution grid.

    Uses backward finite difference: C(t+dt) and C(t) from solution grid.
    The grid operates in tau space; we convert tau - calendar t for Theta.

    Args:
        u_grid: Full solution array of shape (N_t+1, N_x).
        grid: The UniformGrid used for the solve.
        params: Transform parameter dict.
        S0: Spot price.

    Returns:
        Theta (dC/dt).
    """
    sigma = params["sigma"]
    T_calendar = params["T"]

    # Grid indices: -1 = t=0 (today), -2 = one step back in tau (later in calendar)
    tau_last = grid.t_nodes[-1]
    tau_prev = grid.t_nodes[-2]

    # Convert tau to calendar time: t = T - 2*tau / sigma^2
    t_last = T_calendar - 2.0 * tau_last / (sigma ** 2)
    t_prev = T_calendar - 2.0 * tau_prev / (sigma ** 2)

    C_last = _price_at_S(u_grid, grid, params, S0)
    C_prev = _price_at_S_at_index(u_grid, grid, params, S0, -2, tau_prev)

    # dC/dt in calendar time (t_prev > t_last since tau runs forward)
    # theta = dC/dt where t is calendar time (forward from today)
    # t_last = today (t=0), t_prev = one step into the future (t > 0)
    # dC/dt = (C_future - C_today) / dt
    dC_dt = (C_prev - C_last) / (t_prev - t_last)

    return dC_dt


def vega(
    S0: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
    N_x: int = 500,
    N_t: int = 500,
) -> float:
    """Compute Vega = dC/dσ by bumping sigma and re-solving.

    Args:
        S0: Spot price.
        K: Strike price.
        r: Risk-free rate.
        q: Dividend yield.
        sigma: Volatility.
        T: Time to expiry.
        N_x: Spatial grid points.
        N_t: Time steps.

    Returns:
        Vega.
    """
    bump = 0.01
    C_up, _ = _price_european_call(S0, K, r, q, sigma + bump, T, N_x, N_t)
    C_down, _ = _price_european_call(S0, K, r, q, sigma - bump, T, N_x, N_t)
    return (C_up - C_down) / (2.0 * bump)


def rho(
    S0: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
    N_x: int = 500,
    N_t: int = 500,
) -> float:
    """Compute Rho = dC/dr by bumping r and re-solving.

    Args:
        S0: Spot price.
        K: Strike price.
        r: Risk-free rate.
        q: Dividend yield.
        sigma: Volatility.
        T: Time to expiry.
        N_x: Spatial grid points.
        N_t: Time steps.

    Returns:
        Rho.
    """
    bump = 0.0001
    C_up, _ = _price_european_call(S0, K, r + bump, q, sigma, T, N_x, N_t)
    C_down, _ = _price_european_call(S0, K, r - bump, q, sigma, T, N_x, N_t)
    return (C_up - C_down) / (2.0 * bump)


def compute_all_greeks(
    S0: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
    N_x: int = 500,
    N_t: int = 500,
) -> dict[str, float]:
    """Compute all five Greeks for a European call option.

    Args:
        S0: Spot price.
        K: Strike price.
        r: Risk-free rate.
        q: Dividend yield.
        sigma: Volatility.
        T: Time to expiry.
        N_x: Spatial grid points.
        N_t: Time steps.

    Returns:
        Dict with keys: delta, gamma, theta, vega, rho.
    """
    price, (u_grid, grid, params) = _price_european_call(S0, K, r, q, sigma, T, N_x, N_t)

    d = delta(u_grid, grid, params, S0)
    g = gamma(u_grid, grid, params, S0)
    th = theta(u_grid, grid, params, S0)
    v = vega(S0, K, r, q, sigma, T, N_x, N_t)
    rh = rho(S0, K, r, q, sigma, T, N_x, N_t)

    return {"delta": d, "gamma": g, "theta": th, "vega": v, "rho": rh}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------



def _interpolate_u(
    u_slice: np.ndarray,
    grid: UniformGrid,
    x_target: float,
) -> float:
    """Linearly interpolate u at an arbitrary x position.

    Args:
        u_slice: 1-D array of u values on the spatial grid.
        grid: The UniformGrid.
        x_target: x coordinate at which to interpolate.

    Returns:
        Interpolated u value at x_target.
    """
    x_frac = (x_target - grid.x_min) / grid.dx
    idx_lo = int(np.floor(x_frac))
    idx_hi = idx_lo + 1

    # Clamp to grid bounds
    if idx_lo < 0:
        return float(u_slice[0])
    if idx_hi >= grid.N_x:
        return float(u_slice[grid.N_x - 1])

    x_lo = grid.x_nodes[idx_lo]
    x_hi = grid.x_nodes[idx_hi]
    w = (x_target - x_lo) / (x_hi - x_lo)
    return float((1.0 - w) * u_slice[idx_lo] + w * u_slice[idx_hi])


def _price_at_S(
    u_grid: np.ndarray,
    grid: UniformGrid,
    params: dict,
    S: float,
) -> float:
    """Extract option price at a given spot price S from the solution grid.

    Uses linear interpolation of u at the exact x_target to avoid
    discretisation error from the nearest-node lookup.

    Args:
        u_grid: Full solution array of shape (N_t+1, N_x).
        grid: The UniformGrid used for the solve.
        params: Transform parameter dict.
        S: Spot price.

    Returns:
        Option price C(S).
    """
    x_target = spot_to_x(S, params["K"])
    u_interp = _interpolate_u(u_grid[-1, :], grid, x_target)
    tau_now = grid.t_nodes[-1]  # tau at today (last time step)
    return float(u_to_price(u_interp, x_target, tau_now, params))


def _price_at_S_at_index(
    u_grid: np.ndarray,
    grid: UniformGrid,
    params: dict,
    S: float,
    t_idx: int,
    tau: float,
) -> float:
    """Extract option price at spot S from a specific time index.

    Uses linear interpolation of u at the exact x_target.

    Args:
        u_grid: Full solution array.
        grid: The UniformGrid.
        params: Transform parameter dict.
        S: Spot price.
        t_idx: Time index in u_grid.
        tau: Heat-equation time at this index.

    Returns:
        Option price C(S).
    """
    x_target = spot_to_x(S, params["K"])
    u_interp = _interpolate_u(u_grid[t_idx, :], grid, x_target)
    return float(u_to_price(u_interp, x_target, tau, params))


def _price_european_call(
    S0: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
    N_x: int,
    N_t: int,
) -> tuple[float, tuple[Any, ...]]:
    """Price a European call and return (price, (u_grid, grid, params))."""
    params = bs_to_heat_params(K, r, q, sigma, T)
    x0 = spot_to_x(S0, K)

    # Set spatial grid: x in [-5, 5] for typical parameter ranges
    # IMPORTANT: The heat equation operates in tau space, not calendar time.
    # tau_max = sigma^2 * T / 2
    tau_max = (sigma ** 2) * T / 2.0
    x_range = 6.0
    grid = UniformGrid(x_min=-x_range, x_max=x_range, N_x=N_x, T=tau_max, N_t=N_t)

    u0 = european_call_ic(grid.x_nodes, params)
    bc = NeumannBC()
    solver = HeatSolver(grid, scheme="cn", bc=bc)
    u_grid = solver.solve(u0)

    # Price at t=0: tau = sigma^2 * T / 2 = tau_max = grid.T (last time step)
    tau0 = time_to_tau(0.0, T, sigma)
    u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
    price = float(u_to_price(u_interp, x0, tau0, params))

    return price, (u_grid, grid, params)
