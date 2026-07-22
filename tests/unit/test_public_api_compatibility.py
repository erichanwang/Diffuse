"""Regression tests for documented Python keyword interfaces."""

from inspect import signature

import pytest

from diffuse.finance.greeks import compute_all_greeks, delta, gamma, rho, theta, vega
from diffuse.finance.payoffs import barrier_knock_out_bc
from diffuse.finance.transform import (
    bs_to_heat_params,
    price_to_u,
    spot_to_x,
    time_to_tau,
)
from diffuse.solver.grid import UniformGrid


@pytest.mark.parametrize(
    ("function", "keyword_names"),
    [
        (bs_to_heat_params, ["K", "r", "q", "sigma", "T"]),
        (spot_to_x, ["S", "K"]),
        (time_to_tau, ["t", "T", "sigma"]),
        (price_to_u, ["C", "x", "tau", "params"]),
        (barrier_knock_out_bc, ["barrier_S", "params"]),
        (delta, ["u_grid", "grid", "params", "S0"]),
        (gamma, ["u_grid", "grid", "params", "S0"]),
        (theta, ["u_grid", "grid", "params", "S0"]),
        (vega, ["S0", "K", "r", "q", "sigma", "T", "N_x", "N_t"]),
        (rho, ["S0", "K", "r", "q", "sigma", "T", "N_x", "N_t"]),
        (
            compute_all_greeks,
            ["S0", "K", "r", "q", "sigma", "T", "N_x", "N_t"],
        ),
    ],
)
def test_public_keyword_names_are_stable(function, keyword_names):
    assert list(signature(function).parameters) == keyword_names


def test_documented_grid_and_greeks_keyword_calls():
    grid = UniformGrid(x_min=-5, x_max=5, N_x=50, T=0.02, N_t=50)
    greeks = compute_all_greeks(
        S0=100,
        K=100,
        r=0.05,
        q=0.0,
        sigma=0.2,
        T=1.0,
        N_x=50,
        N_t=50,
    )

    assert grid.N_x == 50
    assert set(greeks) == {"delta", "gamma", "theta", "vega", "rho"}


def test_transform_and_payoff_keyword_calls():
    params = bs_to_heat_params(K=100, r=0.05, q=0.0, sigma=0.2, T=1.0)

    assert spot_to_x(S=100.0, K=100.0) == pytest.approx(0.0)
    assert time_to_tau(t=0.0, T=1.0, sigma=0.2) == pytest.approx(0.02)
    assert price_to_u(C=10.0, x=0.0, tau=0.02, params=params) > 0
    assert barrier_knock_out_bc(barrier_S=120.0, params=params) is not None
