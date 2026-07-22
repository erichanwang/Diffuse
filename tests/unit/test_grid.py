"""Unit tests for UniformGrid class."""

import numpy as np
import pytest

from diffuse.solver.grid import UniformGrid


class TestUniformGrid:
    """Tests for the UniformGrid spatial/temporal grid."""

    def test_basic_construction(self):
        grid = UniformGrid(x_min=-5, x_max=5, n_x=100, maturity=1.0, n_t=100)
        assert grid.x_min == -5
        assert grid.x_max == 5
        assert grid.N_x == 100
        assert grid.T == 1.0
        assert grid.N_t == 100

    def test_dx_property(self):
        grid = UniformGrid(x_min=-5, x_max=5, n_x=101, maturity=1.0, n_t=100)
        expected_dx = 10.0 / 100.0  # 0.1
        assert abs(grid.dx - expected_dx) < 1e-14

    def test_dt_property(self):
        grid = UniformGrid(x_min=-5, x_max=5, n_x=100, maturity=1.0, n_t=100)
        assert abs(grid.dt - 0.01) < 1e-14

    def test_x_nodes(self):
        grid = UniformGrid(x_min=-5, x_max=5, n_x=101, maturity=1.0, n_t=100)
        nodes = grid.x_nodes
        assert len(nodes) == 101
        assert abs(nodes[0] + 5.0) < 1e-14
        assert abs(nodes[-1] - 5.0) < 1e-14
        assert np.allclose(np.diff(nodes), grid.dx)

    def test_t_nodes(self):
        grid = UniformGrid(x_min=-5, x_max=5, n_x=100, maturity=1.0, n_t=100)
        nodes = grid.t_nodes
        assert len(nodes) == 101  # N_t + 1
        assert abs(nodes[0] - 0.0) < 1e-14
        assert abs(nodes[-1] - 1.0) < 1e-14

    def test_nx_too_small_raises(self):
        with pytest.raises(ValueError, match="N_x must be >= 50"):
            UniformGrid(x_min=-5, x_max=5, n_x=49, maturity=1.0, n_t=100)

    def test_nt_too_small_raises(self):
        with pytest.raises(ValueError, match="N_t must be >= 50"):
            UniformGrid(x_min=-5, x_max=5, n_x=100, maturity=1.0, n_t=49)

    def test_x_max_less_than_x_min_raises(self):
        with pytest.raises(ValueError, match="x_max"):
            UniformGrid(x_min=5, x_max=-5, n_x=100, maturity=1.0, n_t=100)

    def test_t_zero_raises(self):
        with pytest.raises(ValueError, match="T must be > 0"):
            UniformGrid(x_min=-5, x_max=5, n_x=100, maturity=0.0, n_t=100)

    def test_minimum_valid_grid(self):
        grid = UniformGrid(x_min=-5, x_max=5, n_x=50, maturity=0.1, n_t=50)
        assert grid.N_x == 50
        assert grid.N_t == 50
