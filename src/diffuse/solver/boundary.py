"""Boundary conditions for the heat equation PDE solver.

Provides Dirichlet (fixed-value) and Neumann (zero-derivative) boundary conditions.
"""

from collections.abc import Callable

import numpy as np


class DirichletBC:
    """Dirichlet (fixed-value) boundary condition.

    Prescribes fixed values at the left and right boundaries:
        u(x_min, tau) = left_value_fn(tau)
        u(x_max, tau) = right_value_fn(tau)

    Args:
        left_value_fn: Callable that takes tau and returns the left boundary value.
        right_value_fn: Callable that takes tau and returns the right boundary value.
    """

    def __init__(
        self,
        left_value_fn: Callable[[float], float],
        right_value_fn: Callable[[float], float],
    ) -> None:
        self.left_value_fn = left_value_fn
        self.right_value_fn = right_value_fn

    def apply(self, u: np.ndarray, tau: float) -> None:
        """Apply Dirichlet boundary conditions in-place.

        Args:
            u: Solution array of shape (N_x,) modified in place.
            tau: Current time in heat space.
        """
        u[0] = self.left_value_fn(tau)
        u[-1] = self.right_value_fn(tau)


class NeumannBC:
    """Neumann (zero-derivative / no-flux) boundary condition.

    Enforces zero derivative at the far-field boundaries:
        du/dx(x_min) = 0  →  u[0] = u[1]
        du/dx(x_max) = 0  →  u[-1] = u[-2]
    """

    def apply(self, u: np.ndarray, tau: float) -> None:
        """Apply zero-derivative Neumann boundary conditions in-place.

        Args:
            u: Solution array of shape (N_x,) modified in place.
            tau: Current time in heat space (unused, for interface consistency).
        """
        _ = tau  # unused but consistent with DirichletBC interface
        u[0] = u[1]
        u[-1] = u[-2]
