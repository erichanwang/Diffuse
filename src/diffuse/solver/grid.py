"""Spatial and temporal grid for the heat equation PDE solver."""

import numpy as np


class UniformGrid:
    """Uniform 1-D spatial grid with uniform time stepping.

    Args:
        x_min: Left boundary in log-moneyness space.
        x_max: Right boundary in log-moneyness space.
        N_x: Number of spatial grid points (must be >= 50).
        T: Total time to expiry in years.
        N_t: Number of time steps (must be >= 50).
    """

    def __init__(
        self,
        x_min: float,
        x_max: float,
        N_x: int,  # noqa: N803
        T: float,  # noqa: N803
        N_t: int,  # noqa: N803
    ) -> None:
        if N_x < 50:
            raise ValueError(f"N_x must be >= 50, got {N_x}")
        if N_t < 50:
            raise ValueError(f"N_t must be >= 50, got {N_t}")
        if x_max <= x_min:
            raise ValueError(f"x_max ({x_max}) must be > x_min ({x_min})")
        if T <= 0:
            raise ValueError(f"T must be > 0, got {T}")

        self.x_min = x_min
        self.x_max = x_max
        self.N_x = N_x
        self.T = T
        self.N_t = N_t

    @property
    def dx(self) -> float:
        """Spatial step size."""
        return (self.x_max - self.x_min) / (self.N_x - 1)

    @property
    def dt(self) -> float:
        """Time step size."""
        return self.T / self.N_t

    @property
    def x_nodes(self) -> np.ndarray:
        """Spatial grid nodes (linspace from x_min to x_max)."""
        return np.linspace(self.x_min, self.x_max, self.N_x)

    @property
    def t_nodes(self) -> np.ndarray:
        """Time grid nodes (linspace from 0 to T)."""
        return np.linspace(0.0, self.T, self.N_t + 1)
