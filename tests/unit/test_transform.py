"""Unit tests for Black-Scholes ↔ heat equation transforms."""

import numpy as np
import pytest

from diffuse.finance.transform import (
    bs_to_heat_params,
    price_to_u,
    spot_to_x,
    time_to_tau,
    u_to_price,
)


class TestTransform:
    """Tests for the BS-to-heat equation change of variables."""

    def test_basic_params(self):
        params = bs_to_heat_params(
            strike=100, r=0.05, q=0.0, sigma=0.2, maturity=1.0
        )
        assert "alpha" in params
        assert "beta" in params
        assert params["K"] == 100.0
        assert params["r"] == 0.05
        assert params["sigma"] == 0.2

    def test_spot_to_x_at_the_money(self):
        x = spot_to_x(100.0, 100.0)
        assert abs(x - 0.0) < 1e-14

    def test_spot_to_x_in_the_money(self):
        x = spot_to_x(110.0, 100.0)
        assert x > 0

    def test_spot_to_x_array(self):
        spots = np.array([50, 100, 200])
        x = spot_to_x(spots, 100.0)
        assert x.shape == (3,)
        assert x[1] == pytest.approx(0.0, abs=1e-14)

    def test_time_to_tau_at_expiry(self):
        tau = time_to_tau(1.0, 1.0, 0.2)  # t=T → tau=0
        assert abs(tau - 0.0) < 1e-14

    def test_time_to_tau_at_start(self):
        tau = time_to_tau(0.0, 1.0, 0.2)  # t=0 → tau = sigma^2 * T / 2
        expected = (0.2 ** 2) * 1.0 / 2.0  # 0.02
        assert abs(tau - expected) < 1e-14

    def test_roundtrip_transform(self):
        """u_to_price(price_to_u(C)) should give back C."""
        params = bs_to_heat_params(
            strike=100, r=0.05, q=0.0, sigma=0.2, maturity=1.0
        )
        x = 0.0
        tau = 0.01
        original_price = 10.0

        u_val = price_to_u(original_price, x, tau, params)
        recovered_price = u_to_price(u_val, x, tau, params)

        assert abs(recovered_price - original_price) < 1e-10

    def test_price_to_u_atm(self):
        """At the money, x=0: u = C/K * exp(-beta*tau)."""
        params = bs_to_heat_params(
            strike=100, r=0.05, q=0.0, sigma=0.2, maturity=1.0
        )
        price = 10.0
        x = 0.0
        tau = 0.02
        u_val = price_to_u(price, x, tau, params)
        assert u_val > 0
