"""Pytest configuration and shared fixtures for the diffuse test suite."""

import pytest


@pytest.fixture
def sample_params():
    """Standard test parameters: K=100, r=0.05, q=0, sigma=0.2, T=1.0."""
    from diffuse.finance.transform import bs_to_heat_params
    return bs_to_heat_params(
        strike=100.0, r=0.05, q=0.0, sigma=0.2, maturity=1.0
    )
