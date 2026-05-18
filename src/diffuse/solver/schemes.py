"""Numerical schemes for the 1-D heat equation du/dt = d²u/dx².

Implements three schemes:
  - FTCS: Forward-Time Centered-Space (explicit, conditionally stable)
  - BTCS: Backward-Time Centered-Space (implicit, unconditionally stable)
  - Crank-Nicolson: theta=0.5 blend (implicit, unconditionally stable, 2nd-order)
"""

import numpy as np


def _thomas_algorithm(a: np.ndarray, b: np.ndarray, c: np.ndarray, d: np.ndarray) -> np.ndarray:
    """Thomas algorithm for solving a tridiagonal system.

    Solves the system:
        a[j] * u[j-1] + b[j] * u[j] + c[j] * u[j+1] = d[j]

    for j = 1, ..., N-2, with a[0] = c[-1] = 0 (no boundary coupling).

    Args:
        a: Lower diagonal, length N (a[0] unused).
        b: Main diagonal, length N.
        c: Upper diagonal, length N (c[-1] unused).
        d: Right-hand side, length N.

    Returns:
        Solution array u of length N.
    """
    n = len(b)
    c_prime = np.zeros(n - 1)
    d_prime = np.zeros(n)

    # Forward sweep
    c_prime[0] = c[0] / b[0]
    d_prime[0] = d[0] / b[0]

    for i in range(1, n):
        denom = b[i] - a[i] * c_prime[i - 1]
        if i < n - 1:
            c_prime[i] = c[i] / denom
        d_prime[i] = (d[i] - a[i] * d_prime[i - 1]) / denom

    # Back substitution
    u = np.zeros(n)
    u[-1] = d_prime[-1]
    for i in range(n - 2, -1, -1):
        u[i] = d_prime[i] - c_prime[i] * u[i + 1]

    return u


def ftcs_step(u: np.ndarray, r: float) -> np.ndarray:
    """Explicit Forward-Time Centered-Space step.

    Formula: u_new[j] = u[j] + r * (u[j+1] - 2*u[j] + u[j-1])

    Args:
        u: Current solution array of shape (N_x,).
        r: Courant number r = dt / dx^2.

    Returns:
        Updated solution array at next time step.

    Raises:
        ValueError: If r > 0.5 (FTCS is unstable in this regime).
    """
    if r > 0.5:
        raise ValueError(
            f"FTCS is unstable for r > 0.5 (r = {r}). "
            "Use a finer grid or an implicit scheme (BTCS or CN)."
        )

    n = len(u)
    u_new = np.zeros_like(u)

    # Interior points
    for j in range(1, n - 1):
        u_new[j] = u[j] + r * (u[j + 1] - 2.0 * u[j] + u[j - 1])

    # Boundaries unchanged (will be set by BC layer)
    u_new[0] = u[0]
    u_new[-1] = u[-1]

    return u_new


def btcs_step(u: np.ndarray, r: float) -> np.ndarray:
    """Implicit Backward-Time Centered-Space step using Thomas algorithm.

    Solves: -r*u[j-1] + (1+2r)*u[j] - r*u[j+1] = u_old[j]

    Unconditionally stable.

    Args:
        u: Current solution array of shape (N_x,).
        r: Courant number r = dt / dx^2.

    Returns:
        Updated solution array at next time step.
    """
    n = len(u)
    a = np.zeros(n)
    b = np.zeros(n)
    c = np.zeros(n)
    d = np.zeros(n)

    # Set up the tridiagonal system
    # Interior: -r * u[j-1] + (1 + 2r) * u[j] - r * u[j+1] = u_old[j]
    for j in range(n):
        a[j] = -r
        b[j] = 1.0 + 2.0 * r
        c[j] = -r
        d[j] = u[j]

    # Boundary conditions: u[0] and u[n-1] are fixed by BC layer,
    # so set identity rows at boundaries in the tridiagonal system.
    a[0], b[0], c[0], d[0] = 0.0, 1.0, 0.0, u[0]
    a[-1], b[-1], c[-1], d[-1] = 0.0, 1.0, 0.0, u[-1]

    return _thomas_algorithm(a, b, c, d)


def cn_step(u: np.ndarray, r: float) -> np.ndarray:
    """Crank-Nicolson step (theta=0.5) using Thomas algorithm.

    LHS tridiagonal:
        -r/2 * u[j-1] + (1+r) * u[j] - r/2 * u[j+1]

    RHS:
        r/2 * u[j-1] + (1-r) * u[j] + r/2 * u[j+1]

    Unconditionally stable, second-order accurate in both time and space.

    This is the DEFAULT scheme.

    Args:
        u: Current solution array of shape (N_x,).
        r: Courant number r = dt / dx^2.

    Returns:
        Updated solution array at next time step.
    """
    n = len(u)
    half_r = r / 2.0

    a = np.zeros(n)
    b = np.zeros(n)
    c = np.zeros(n)
    d = np.zeros(n)

    # Set up tridiagonal system
    for j in range(n):
        a[j] = -half_r
        b[j] = 1.0 + r
        c[j] = -half_r

    # Compute RHS
    for j in range(1, n - 1):
        d[j] = half_r * u[j - 1] + (1.0 - r) * u[j] + half_r * u[j + 1]

    # Boundary conditions
    a[0], b[0], c[0], d[0] = 0.0, 1.0, 0.0, u[0]
    a[-1], b[-1], c[-1], d[-1] = 0.0, 1.0, 0.0, u[-1]

    return _thomas_algorithm(a, b, c, d)
