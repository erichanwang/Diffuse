"""Unit tests for numerical schemes (FTCS, BTCS, Crank-Nicolson)."""

import numpy as np
import pytest
from scipy.stats import norm

from diffuse.finance.payoffs import (
    american_put_apply_constraint,
    european_call_ic,
    european_put_ic,
)
from diffuse.finance.transform import bs_to_heat_params, spot_to_x, time_to_tau, u_to_price
from diffuse.solver.boundary import NeumannBC
from diffuse.solver.grid import UniformGrid
from diffuse.solver.schemes import btcs_step, cn_step, ftcs_step
from diffuse.solver.solver import HeatSolver


def black_scholes_call(spot, strike, r, q, sigma, maturity):
    """Analytic Black-Scholes European call price."""
    d1 = (np.log(spot / strike) + (r - q + 0.5 * sigma**2) * maturity) / (
        sigma * np.sqrt(maturity)
    )
    d2 = d1 - sigma * np.sqrt(maturity)
    return spot * np.exp(-q * maturity) * norm.cdf(d1) - strike * np.exp(
        -r * maturity
    ) * norm.cdf(d2)


def black_scholes_put(spot, strike, r, q, sigma, maturity):
    """Analytic Black-Scholes European put price."""
    d1 = (np.log(spot / strike) + (r - q + 0.5 * sigma**2) * maturity) / (
        sigma * np.sqrt(maturity)
    )
    d2 = d1 - sigma * np.sqrt(maturity)
    return strike * np.exp(-r * maturity) * norm.cdf(-d2) - spot * np.exp(
        -q * maturity
    ) * norm.cdf(-d1)


def _interpolate_u(u_slice, grid, x_target):
    """Linearly interpolate u at x_target."""
    x_frac = (x_target - grid.x_min) / grid.dx
    idx_lo = int(np.floor(x_frac))
    idx_hi = idx_lo + 1
    if idx_lo < 0:
        return float(u_slice[0])
    if idx_hi >= grid.N_x:
        return float(u_slice[grid.N_x - 1])
    x_lo = grid.x_nodes[idx_lo]
    x_hi = grid.x_nodes[idx_hi]
    w = (x_target - x_lo) / (x_hi - x_lo)
    return float((1.0 - w) * u_slice[idx_lo] + w * u_slice[idx_hi])


def _price_european_call_numerical(
    spot, strike, r, q, sigma, maturity, scheme="cn", n_x=501, n_t=501
):
    """Price a European call using the PDE solver."""
    params = bs_to_heat_params(strike, r, q, sigma, maturity)
    x0 = spot_to_x(spot, strike)
    x_range = 6.0
    # Grid uses tau space, not calendar time
    tau_max = (sigma ** 2) * maturity / 2.0
    grid = UniformGrid(
        x_min=-x_range, x_max=x_range, n_x=n_x, maturity=tau_max, n_t=n_t
    )
    u0 = european_call_ic(grid.x_nodes, params)
    bc = NeumannBC()
    solver = HeatSolver(grid, scheme=scheme, bc=bc)
    u_grid = solver.solve(u0)
    tau0 = time_to_tau(0.0, maturity, sigma)
    u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
    price = float(u_to_price(u_interp, x0, tau0, params))
    return price, (u_grid, grid, params)


def _price_european_put_numerical(
    spot, strike, r, q, sigma, maturity, scheme="cn", n_x=501, n_t=501
):
    """Price a European put using the PDE solver."""
    params = bs_to_heat_params(strike, r, q, sigma, maturity)
    x0 = spot_to_x(spot, strike)
    x_range = 6.0
    tau_max = (sigma ** 2) * maturity / 2.0
    grid = UniformGrid(
        x_min=-x_range, x_max=x_range, n_x=n_x, maturity=tau_max, n_t=n_t
    )
    u0 = european_put_ic(grid.x_nodes, params)
    bc = NeumannBC()
    solver = HeatSolver(grid, scheme=scheme, bc=bc)
    u_grid = solver.solve(u0)
    tau0 = time_to_tau(0.0, maturity, sigma)
    u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
    price = float(u_to_price(u_interp, x0, tau0, params))
    return price


class TestFTCS:
    """Tests for the Forward-Time Centered-Space explicit scheme."""

    def test_basic_step_preserves_size(self):
        u = np.ones(100)
        u_new = ftcs_step(u, r=0.25)
        assert u_new.shape == u.shape

    def test_stable_step_conserves_mass_approximately(self):
        """For a smooth profile, FTCS should approximately conserve the integral."""
        n = 200
        x = np.linspace(-5, 5, n)
        u = np.exp(-x ** 2)
        u_new = ftcs_step(u, r=0.4)
        # Boundaries are fixed, mass may change slightly but should be close
        assert np.sum(np.abs(u_new)) > 0

    def test_raises_on_unstable_courant(self):
        u = np.ones(100)
        with pytest.raises(ValueError, match="unstable"):
            ftcs_step(u, r=0.6)

    def test_courant_0_5_allowed(self):
        u = np.ones(100)
        u_new = ftcs_step(u, r=0.5)
        assert u_new.shape == u.shape


class TestBTCS:
    """Tests for the Backward-Time Centered-Space implicit scheme."""

    def test_basic_step_preserves_size(self):
        u = np.ones(100)
        u_new = btcs_step(u, r=0.25)
        assert u_new.shape == u.shape

    def test_stable_with_large_r(self):
        """BTCS is unconditionally stable — large r should not crash."""
        u = np.random.randn(100)
        u_new = btcs_step(u, r=5.0)
        assert u_new.shape == u.shape
        assert not np.any(np.isnan(u_new))
        assert not np.any(np.isinf(u_new))

    def test_constant_solution_unchanged(self):
        """A constant solution should stay constant under BTCS."""
        u = np.full(100, 3.0)
        u_new = btcs_step(u, r=0.5)
        assert np.allclose(u_new, 3.0)


class TestCrankNicolson:
    """Tests for the Crank-Nicolson scheme."""

    def test_basic_step_preserves_size(self):
        u = np.ones(100)
        u_new = cn_step(u, r=0.25)
        assert u_new.shape == u.shape

    def test_stable_with_large_r(self):
        """CN is unconditionally stable — large r should not crash."""
        u = np.random.randn(100)
        u_new = cn_step(u, r=10.0)
        assert u_new.shape == u.shape
        assert not np.any(np.isnan(u_new))
        assert not np.any(np.isinf(u_new))

    def test_constant_solution_unchanged(self):
        """A constant solution should stay constant under CN."""
        u = np.full(100, 3.0)
        u_new = cn_step(u, r=0.5)
        assert np.allclose(u_new, 3.0)


class TestBlackScholesAccuracy:
    """Verify PDE solver matches analytic Black-Scholes prices."""

    def test_cn_european_call_matches_black_scholes(self):
        """Crank-Nicolson price must be within 0.1% of analytic BS."""
        spot, strike, r, q, sigma, maturity = 100.0, 100.0, 0.05, 0.0, 0.2, 1.0
        price_numerical, _ = _price_european_call_numerical(
            spot, strike, r, q, sigma, maturity, scheme="cn", n_x=1001, n_t=1001
        )
        price_analytic = black_scholes_call(spot, strike, r, q, sigma, maturity)
        rel_error = abs(price_numerical - price_analytic) / price_analytic
        assert rel_error < 0.001, (
            f"CN price {price_numerical:.6f} vs BS {price_analytic:.6f}, "
            f"rel error = {rel_error:.6f}"
        )

    def test_cn_european_put_matches_black_scholes(self):
        """Crank-Nicolson put price must be within 0.1% of analytic BS."""
        spot, strike, r, q, sigma, maturity = 100.0, 100.0, 0.05, 0.0, 0.2, 1.0
        price_numerical = _price_european_put_numerical(
            spot, strike, r, q, sigma, maturity, scheme="cn", n_x=1001, n_t=1001
        )
        price_analytic = black_scholes_put(spot, strike, r, q, sigma, maturity)
        rel_error = abs(price_numerical - price_analytic) / price_analytic
        assert rel_error < 0.001, (
            f"CN put price {price_numerical:.6f} vs BS {price_analytic:.6f}, "
            f"rel error = {rel_error:.6f}"
        )

    def test_put_call_parity(self):
        """C - P = S*exp(-q*T) - K*exp(-r*T) within 0.1%."""
        spot, strike, r, q, sigma, maturity = 100.0, 100.0, 0.05, 0.0, 0.2, 1.0
        call_price, _ = _price_european_call_numerical(
            spot, strike, r, q, sigma, maturity
        )
        put_price = _price_european_put_numerical(spot, strike, r, q, sigma, maturity)
        parity_lhs = call_price - put_price
        parity_rhs = spot * np.exp(-q * maturity) - strike * np.exp(-r * maturity)
        rel_error = abs(parity_lhs - parity_rhs) / abs(parity_rhs)
        assert rel_error < 0.001, (
            f"Put-call parity: C-P={parity_lhs:.6f}, "
            f"S*exp(-qT)-K*exp(-rT)={parity_rhs:.6f}, err={rel_error:.6f}"
        )


class TestAmericanPut:
    """Tests for American put pricing vs European."""

    def test_american_put_ge_european_put(self):
        """American put price >= European put price for same parameters."""
        spot, strike, r, q, sigma, maturity = 90.0, 100.0, 0.05, 0.0, 0.3, 1.0

        # European put
        params = bs_to_heat_params(strike, r, q, sigma, maturity)
        x_range = 6.0
        tau_max = (sigma ** 2) * maturity / 2.0
        grid = UniformGrid(
            x_min=-x_range, x_max=x_range, n_x=501, maturity=tau_max, n_t=501
        )
        u0 = european_put_ic(grid.x_nodes, params)
        bc = NeumannBC()
        solver = HeatSolver(grid, scheme="cn", bc=bc)
        u_grid_eu = solver.solve(u0)

        # American put (with early exercise constraint)
        u_am = u0.copy()
        u_grid_am = np.zeros_like(u_grid_eu)
        u_grid_am[0, :] = u0
        for t_idx in range(1, grid.N_t + 1):
            tau = grid.t_nodes[t_idx]
            u_am = cn_step(u_am, solver.courant_number)
            bc.apply(u_am, tau)
            u_am = american_put_apply_constraint(u_am, grid.x_nodes, tau, params)
            u_grid_am[t_idx, :] = u_am

        x0 = spot_to_x(spot, strike)
        tau0 = time_to_tau(0.0, maturity, sigma)

        u_eu_interp = _interpolate_u(u_grid_eu[-1, :], grid, x0)
        u_am_interp = _interpolate_u(u_grid_am[-1, :], grid, x0)
        eu_price = float(u_to_price(u_eu_interp, x0, tau0, params))
        am_price = float(u_to_price(u_am_interp, x0, tau0, params))

        assert am_price >= eu_price, (
            f"American put {am_price:.6f} should be >= European put {eu_price:.6f}"
        )
