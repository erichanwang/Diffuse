"""Integration tests for Polymarket API client."""

import asyncio

import pytest

from diffuse.markets.polymarket import PolymarketClient


class TestPolymarketClient:
    """Tests for the Polymarket API client."""

    def test_client_initialization(self):
        client = PolymarketClient()
        assert "clob.polymarket.com" in client.clob_base_url
        assert "gamma-api.polymarket.com" in client.gamma_base_url
        assert client.timeout == 30.0

    def test_custom_timeout(self):
        client = PolymarketClient(timeout=15.0)
        assert client.timeout == 15.0

    def test_base_urls_strip_trailing_slash(self):
        client = PolymarketClient(
            clob_base_url="https://clob.polymarket.com/",
            gamma_base_url="https://gamma-api.polymarket.com/",
        )
        assert not client.clob_base_url.endswith("/")
        assert not client.gamma_base_url.endswith("/")

    @pytest.mark.asyncio
    async def test_get_midpoint_price_no_order_book(self):
        """Should return None when order book is empty."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/book",
                params={"token_id": "test_token", "depth": 1},
            ).mock(return_value=Response(200, json={"bids": [], "asks": []}))

            result = await client.get_midpoint_price("test_token")
            assert result is None

    @pytest.mark.asyncio
    async def test_get_midpoint_price_with_bids_only(self):
        """Should return best bid when no asks available."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/book",
                params={"token_id": "test_token", "depth": 1},
            ).mock(
                return_value=Response(
                    200,
                    json={"bids": [{"price": "0.45", "size": "100"}], "asks": []},
                )
            )

            result = await client.get_midpoint_price("test_token")
            assert result == 0.45

    @pytest.mark.asyncio
    async def test_get_midpoint_price_midpoint(self):
        """Should compute correct midpoint from best bid and ask."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/book",
                params={"token_id": "test_token", "depth": 1},
            ).mock(
                return_value=Response(
                    200,
                    json={
                        "bids": [{"price": "0.40", "size": "200"}],
                        "asks": [{"price": "0.60", "size": "150"}],
                    },
                )
            )

            result = await client.get_midpoint_price("test_token")
            assert result == 0.50

    @pytest.mark.asyncio
    async def test_get_midpoint_price_http_error(self):
        """Should return None on HTTP error."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/book",
                params={"token_id": "test_token", "depth": 1},
            ).mock(return_value=Response(500))

            result = await client.get_midpoint_price("test_token")
            assert result is None


class TestPolymarketDiffusionFitting:
    """Tests for diffusion model fitting on probability series."""

    @pytest.mark.asyncio
    async def test_fit_with_too_few_points(self):
        """Fitting with < 10 points should return zeros."""
        client = PolymarketClient()
        series = [(i * 100.0, 0.5) for i in range(5)]
        result = await client.fit_diffusion_to_market(series)
        assert result["mu"] == 0.0
        assert result["sigma"] == 0.0
        assert result["r_squared"] == 0.0

    @pytest.mark.asyncio
    async def test_fit_with_too_few_valid_dt(self):
        """Fitting with < 5 valid dt points should return zeros."""
        client = PolymarketClient()
        # Zero dt between points
        series = [(0.0, 0.5), (0.0, 0.6), (0.0, 0.7), (0.0, 0.8), (0.0, 0.9),
                  (0.0, 0.5), (0.0, 0.6), (0.0, 0.7), (0.0, 0.8), (0.0, 0.9)]
        result = await client.fit_diffusion_to_market(series)
        assert result["mu"] == 0.0
        assert result["sigma"] == 0.0

    @pytest.mark.asyncio
    async def test_fit_constant_probability(self):
        """Fitting constant probability should give near-zero drift."""
        client = PolymarketClient()
        series = [(i * 100.0, 0.6) for i in range(20)]
        result = await client.fit_diffusion_to_market(series)
        assert "mu" in result
        assert "sigma" in result
        assert result["r_squared"] < 0.5

    @pytest.mark.asyncio
    async def test_fit_trending_probability(self):
        """Fitting a trending probability should detect non-zero drift."""
        client = PolymarketClient()
        series = [(i * 100.0, 0.4 + i * 0.01) for i in range(20)]
        result = await client.fit_diffusion_to_market(series)
        assert abs(result["mu"]) > 0
        assert result["r_squared"] > 0.3

    @pytest.mark.asyncio
    async def test_fit_edge_probability_near_zero(self):
        """Fitting with probability near 0 should be handled gracefully."""
        client = PolymarketClient()
        series = [(i * 100.0, 1e-9) for i in range(20)]
        result = await client.fit_diffusion_to_market(series)
        assert "mu" in result
        assert "sigma" in result

    @pytest.mark.asyncio
    async def test_fit_edge_probability_near_one(self):
        """Fitting with probability near 1 should be handled gracefully."""
        client = PolymarketClient()
        series = [(i * 100.0, 1.0 - 1e-9) for i in range(20)]
        result = await client.fit_diffusion_to_market(series)
        assert "mu" in result
        assert "sigma" in result


class TestPolymarketProbabilitySeries:
    """Tests for probability series extraction."""

    @pytest.mark.asyncio
    async def test_get_probability_series_empty_history(self):
        """When price history request fails, should return empty list."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/price/history",
                params={"market": "test_market", "interval": "1h", "limit": 500},
            ).mock(return_value=Response(500))

            result = await client.get_probability_series("test_market")
            assert result == []

    @pytest.mark.asyncio
    async def test_get_probability_series_returns_sorted(self):
        """Probability series should be sorted by timestamp."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        candles = [
            {"t": 3000, "c": 0.6},
            {"t": 1000, "c": 0.5},
            {"t": 2000, "c": 0.55},
        ]

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/price/history",
                params={"market": "test_market", "interval": "1h", "limit": 500},
            ).mock(return_value=Response(200, json=candles))

            result = await client.get_probability_series("test_market")
            assert len(result) == 3
            assert result[0][0] == 1000.0
            assert result[1][0] == 2000.0
            assert result[2][0] == 3000.0

    @pytest.mark.asyncio
    async def test_get_probability_series_ms_to_s(self):
        """Millisecond timestamps (>= 1e12) should be converted to seconds."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        candles = [
            {"t": 1_700_000_000_000, "c": 0.5},
        ]

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/price/history",
                params={"market": "test_market", "interval": "1h", "limit": 500},
            ).mock(return_value=Response(200, json=candles))

            result = await client.get_probability_series("test_market")
            assert len(result) == 1
            assert result[0][0] == 1_700_000_000.0  # converted to seconds

    @pytest.mark.asyncio
    async def test_get_probability_series_filters_bad_prices(self):
        """Prices outside [0, 1] should be filtered out."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        candles = [
            {"t": 1000, "c": 0.5},
            {"t": 2000, "c": 1.5},  # invalid
            {"t": 3000, "c": -0.1},  # invalid
        ]

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/price/history",
                params={"market": "test_market", "interval": "1h", "limit": 500},
            ).mock(return_value=Response(200, json=candles))

            result = await client.get_probability_series("test_market")
            assert len(result) == 1


class TestPolymarketFindMispriced:
    """Tests for mispriced market detection."""

    @pytest.mark.asyncio
    async def test_empty_markets(self):
        """Empty market list should return empty results."""
        client = PolymarketClient()
        result = await client.find_mispriced_markets([], threshold=0.05)
        assert result == []

    @pytest.mark.asyncio
    async def test_missing_market_id(self):
        """Markets without ID should be skipped."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        markets = [{"question": "Will X happen?", "probability": 0.5}]

        with respx.mock:
            result = await client.find_mispriced_markets(markets)
            assert result == []

    @pytest.mark.asyncio
    async def test_missing_probability(self):
        """Markets without probability should be skipped."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        markets = [{"id": "test_id", "question": "Will X happen?"}]

        with respx.mock:
            result = await client.find_mispriced_markets(markets)
            assert result == []

    @pytest.mark.asyncio
    async def test_insufficient_history(self):
        """Markets with insufficient history should be skipped."""
        import httpx
        import respx
        from httpx import Response

        client = PolymarketClient()

        markets = [{"id": "test_id", "question": "Will X happen?", "probability": 0.5}]

        with respx.mock:
            respx.get(
                "https://clob.polymarket.com/price/history",
                params={"market": "test_id", "interval": "1h", "limit": 500},
            ).mock(return_value=Response(200, json=[]))

            result = await client.find_mispriced_markets(markets)
            assert result == []
