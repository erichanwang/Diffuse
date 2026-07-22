"""Unit tests for Greeks computation."""

import numpy as np
import pytest

from diffuse.finance.greeks import compute_all_greeks


class TestGreeks:
    """Tests for Greeks computed from heat equation solution grid."""

    @pytest.fixture
    def greeks(self):
        """Compute Greeks for a standard European call."""
        return compute_all_greeks(
            spot=100, strike=100, r=0.05, q=0.0, sigma=0.2, maturity=1.0,
            n_x=500, n_t=500,
        )

    def test_delta_call_between_0_and_1(self, greeks):
        """Delta of a call should be between 0 and 1."""
        delta = greeks["delta"]
        assert 0.0 < delta < 1.0, f"Expected 0 < delta < 1, got {delta}"

    def test_delta_put_between_neg1_and_0(self):
        """Delta of a put should be between -1 and 0."""
        # Price a put via put-call parity
        greeks_call = compute_all_greeks(
            spot=100, strike=100, r=0.05, q=0.0, sigma=0.2, maturity=1.0,
            n_x=500, n_t=500,
        )
        put_delta = greeks_call["delta"] - np.exp(-0.0 * 1.0)  # delta_put = delta_call - e^(-qT)
        assert -1.0 < put_delta < 0.0, f"Expected -1 < put_delta < 0, got {put_delta}"

    def test_gamma_positive(self, greeks):
        """Gamma should be positive for both calls and puts."""
        gamma = greeks["gamma"]
        assert gamma > 0, f"Expected gamma > 0, got {gamma}"

    def test_theta_negative_for_long_option(self, greeks):
        """Theta (time decay) should be negative for a long call."""
        theta = greeks["theta"]
        assert theta < 0, f"Expected theta < 0, got {theta}"

    def test_vega_positive(self, greeks):
        """Vega should be positive for a long option."""
        vega = greeks["vega"]
        assert vega > 0, f"Expected vega > 0, got {vega}"

    def test_rho_positive_for_call(self, greeks):
        """Rho should be positive for a call option."""
        rho = greeks["rho"]
        assert rho > 0, f"Expected rho > 0, got {rho}"

    def test_all_keys_present(self, greeks):
        """All five Greeks should be present in the result."""
        for key in ["delta", "gamma", "theta", "vega", "rho"]:
            assert key in greeks
            assert isinstance(greeks[key], float)
