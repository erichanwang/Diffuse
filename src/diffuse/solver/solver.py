"""Heat equation PDE solver orchestrator.

The HeatSolver class takes a grid, a numerical scheme, and boundary conditions,
then steps the heat equation forward in time from an initial condition.
"""

from typing import Literal

import numpy as np

from diffuse.solver.boundary import DirichletBC, NeumannBC
from diffuse.solver.grid import UniformGrid
from diffuse.solver.schemes import btcs_step, cn_step, ftcs_step

SchemeStr = Literal["cn", "ftcs", "btcs"]


class HeatSolver:
    """Orchestrates solving the 1-D heat equation du/dtau = d²u/dx².

    Args:
        grid: A UniformGrid specifying spatial and temporal discretization.
        scheme: Numerical scheme identifier ("cn", "ftcs", or "btcs").
        bc: Boundary condition object with an apply(u, tau) method.

    Example:
        grid = UniformGrid(x_min=-5, x_max=5, n_x=500, maturity=1.0, n_t=500)
        bc = DirichletBC(lambda tau: 0.0, lambda tau: 0.0)
        solver = HeatSolver(grid, scheme="cn", bc=bc)
        u_history = solver.solve(u_initial)
    """

    def __init__(
        self,
        grid: UniformGrid,
        scheme: SchemeStr = "cn",
        bc: DirichletBC | NeumannBC | None = None,
    ) -> None:
        if scheme not in ("cn", "ftcs", "btcs"):
            raise ValueError(
                f"Unknown scheme '{scheme}'. Must be one of: cn, ftcs, btcs."
            )

        self.grid = grid
        self.scheme = scheme
        self.bc = bc

        # Courant number r = dt / dx^2
        self._r = grid.dt / (grid.dx ** 2)

    @property
    def courant_number(self) -> float:
        """Return the Courant number r = dt / dx^2."""
        return self._r

    def solve(self, u_initial: np.ndarray) -> np.ndarray:
        """Solve the heat equation from initial condition.

        Args:
            u_initial: Initial condition array of shape (N_x,).

        Returns:
            Solution array of shape (N_t + 1, N_x) where u[t_idx, :] gives
            the solution at time step t_idx.
        """
        n_x = self.grid.N_x
        n_t = self.grid.N_t

        if len(u_initial) != n_x:
            raise ValueError(
                f"u_initial length ({len(u_initial)}) must match grid.N_x ({n_x})"
            )

        # Store full solution history
        u_history = np.zeros((n_t + 1, n_x))
        u_history[0, :] = u_initial.copy()

        u = u_initial.copy()

        # Select step function
        if self.scheme == "ftcs":
            step_fn = ftcs_step
        elif self.scheme == "btcs":
            step_fn = btcs_step
        else:
            step_fn = cn_step

        # Time stepping
        for t_idx in range(1, n_t + 1):
            tau = self.grid.t_nodes[t_idx]

            u = step_fn(u, self._r)

            # Apply boundary conditions
            if self.bc is not None:
                self.bc.apply(u, tau)

            u_history[t_idx, :] = u

        return u_history
