"""Integration tests for Manifold Markets API client."""

import pytest

from diffuse.markets.manifold import ManifoldClient, _unzip


class TestManifoldClient:
    """Tests for the Manifold Markets API client."""

    def test_client_initialization(self):
        client = ManifoldClient()
        assert client.base_url == "https://api.manifold.markets/v0"
        assert client.timeout == 30.0


class TestDiffusionFitting:
    """Tests for diffusion model fitting on probability series."""

    @pytest.mark.asyncio
    async def test_fit_with_too_few_points(self):
        """Fitting with < 10 points should return zeros."""
        client = ManifoldClient()
        series = [(i * 100.0, 0.5) for i in range(5)]
        result = await client.fit_diffusion_to_market(series)
        assert result["mu"] == 0.0
        assert result["sigma"] == 0.0

    @pytest.mark.asyncio
    async def test_fit_constant_probability(self):
        """Fitting constant probability should give near-zero drift."""
        client = ManifoldClient()
        series = [(i * 100.0, 0.6) for i in range(20)]
        result = await client.fit_diffusion_to_market(series)
        assert "mu" in result
        assert "sigma" in result
        # R-squared should be very low for no-trend data
        assert result["r_squared"] < 0.5

    @pytest.mark.asyncio
    async def test_fit_trending_probability(self):
        """Fitting a trending probability should detect non-zero drift."""
        client = ManifoldClient()
        # Simulate probability trending from 0.4 to 0.6
        series = [(i * 100.0, 0.4 + i * 0.01) for i in range(20)]
        result = await client.fit_diffusion_to_market(series)
        assert abs(result["mu"]) > 0
        assert result["r_squared"] > 0.3


class TestUnzip:
    """Tests for the _unzip helper."""

    def test_empty(self):
        assert _unzip([]) == ([], [])

    def test_basic(self):
        a, b = _unzip([(1.0, 2.0), (3.0, 4.0)])
        assert a == [1.0, 3.0]
        assert b == [2.0, 4.0]
