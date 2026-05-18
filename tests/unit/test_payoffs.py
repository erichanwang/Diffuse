"""Unit tests for payoff terminal conditions."""

import numpy as np

from diffuse.finance.payoffs import (
    american_put_apply_constraint,
    european_call_ic,
    european_put_ic,
)
from diffuse.finance.transform import bs_to_heat_params


class TestEuropeanCallIC:
    """Tests for European call initial condition in heat space."""

    def test_deep_otm_is_zero(self, sample_params):
        """Deep out-of-the-money (S << K) call should have u ≈ 0."""
        x_nodes = np.array([-5.0, -4.0, -3.0])
        u = european_call_ic(x_nodes, sample_params)
        assert np.all(u >= 0)  # non-negative
        assert u[0] < 1e-4  # very small at S << K

    def test_deep_itm_scales(self, sample_params):
        """Deep in-the-money should have positive u."""
        x_nodes = np.array([2.0, 3.0])
        u = european_call_ic(x_nodes, sample_params)
        assert np.all(u > 0)

    def test_atm_is_zero(self, sample_params):
        """At the money (x=0), the call payoff max(e^0-1,0) = 0, so u=0."""
        x_nodes = np.array([0.0])
        u = european_call_ic(x_nodes, sample_params)
        assert u[0] == 0.0


class TestEuropeanPutIC:
    """Tests for European put initial condition in heat space."""

    def test_deep_otm_is_zero(self, sample_params):
        """Deep out-of-the-money (S >> K) put should have u ≈ 0."""
        x_nodes = np.array([3.0, 4.0, 5.0])
        u = european_put_ic(x_nodes, sample_params)
        assert np.all(u >= 0)
        assert u[-1] < 1e-4

    def test_deep_itm_positive(self, sample_params):
        """Deep in-the-money put should have positive u."""
        x_nodes = np.array([-3.0, -4.0])
        u = european_put_ic(x_nodes, sample_params)
        assert np.all(u > 0)

    def test_atm_is_zero(self, sample_params):
        """At the money (x=0), the put payoff max(1-e^0,0) = 0, so u=0."""
        x_nodes = np.array([0.0])
        u = european_put_ic(x_nodes, sample_params)
        assert u[0] == 0.0


class TestAmericanPutConstraint:
    """Tests for American put early exercise constraint."""

    def test_constraint_does_not_decrease(self, sample_params):
        """Applying the constraint should never decrease u."""
        x_nodes = np.linspace(-3, 3, 101)
        # Start from European put IC
        u = european_put_ic(x_nodes, sample_params)
        u_constrained = american_put_apply_constraint(u, x_nodes, 0.0, sample_params)
        assert np.all(u_constrained >= u)
