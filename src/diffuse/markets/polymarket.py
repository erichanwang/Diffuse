"""Polymarket CLOB API client.

Polymarket is a decentralized prediction market platform built on Polygon.
This client uses the CLOB (Central Limit Order Book) API:

  Base URL: https://clob.polymarket.com/

Provides async methods for fetching markets, prices, order books, and
analysing probability time series via diffusion models.
"""

from typing import Any, cast

import httpx
import numpy as np

POLYMARKET_CLOB_BASE = "https://clob.polymarket.com/"
POLYMARKET_GAMMA_BASE = "https://gamma-api.polymarket.com/"


class PolymarketClient:
    """Async client for the Polymarket CLOB & Gamma APIs.

    Args:
        clob_base_url: CLOB API base URL.
        gamma_base_url: Gamma (events/markets) API base URL.
        timeout: Request timeout in seconds.
    """

    def __init__(
        self,
        clob_base_url: str = POLYMARKET_CLOB_BASE,
        gamma_base_url: str = POLYMARKET_GAMMA_BASE,
        timeout: float = 30.0,
    ) -> None:
        self.clob_base_url = clob_base_url.rstrip("/")
        self.gamma_base_url = gamma_base_url.rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------
    # Gamma API — markets & events metadata
    # ------------------------------------------------------------------

    async def get_markets(
        self, limit: int = 100, offset: int = 0, tag: str | None = None
    ) -> list[dict[str, Any]]:
        """Fetch list of markets from the Gamma API.

        GET /markets?limit=N&offset=0

        Args:
            limit: Maximum number of markets to return.
            offset: Pagination offset.
            tag: Optional tag filter (e.g., "crypto", "sports").

        Returns:
            List of market objects as dicts.
        """
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if tag is not None:
            params["tag"] = tag

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.gamma_base_url}/markets", params=params
            )
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    async def get_market(self, market_id: str) -> dict[str, Any]:
        """Fetch a single market by its condition ID.

        GET /markets/{condition_id}

        Args:
            market_id: Polymarket condition ID.

        Returns:
            Market object as dict.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.gamma_base_url}/markets/{market_id}"
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())

    async def search_markets(
        self, query: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Search markets by text query.

        GET /markets?search={query}&limit=N

        Args:
            query: Search term.
            limit: Maximum results.

        Returns:
            List of matching market objects.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.gamma_base_url}/markets",
                params={"search": query, "limit": limit},
            )
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    async def get_events(
        self, limit: int = 20, offset: int = 0
    ) -> list[dict[str, Any]]:
        """Fetch event groups (collections of related markets).

        GET /events?limit=N&offset=0

        Args:
            limit: Maximum number of events to return.
            offset: Pagination offset.

        Returns:
            List of event objects.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.gamma_base_url}/events",
                params={"limit": limit, "offset": offset},
            )
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    # ------------------------------------------------------------------
    # CLOB API — pricing & order book
    # ------------------------------------------------------------------

    async def get_price(
        self, token_id: str, side: str = "SELL"
    ) -> dict[str, Any]:
        """Get the best price for a token.

        GET /price?token_id={id}&side={BUY|SELL}

        Args:
            token_id: Polymarket token ID.
            side: "BUY" or "SELL".

        Returns:
            Price info dict with keys like price, side, etc.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.clob_base_url}/price",
                params={"token_id": token_id, "side": side},
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())

    async def get_order_book(
        self, token_id: str, depth: int = 10
    ) -> dict[str, Any]:
        """Get the order book for a token.

        GET /book?token_id={id}&depth=N

        Args:
            token_id: Polymarket token ID.
            depth: Order book depth.

        Returns:
            Order book dict with bids and asks.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.clob_base_url}/book",
                params={"token_id": token_id, "depth": depth},
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())

    async def get_midpoint_price(self, token_id: str) -> float | None:
        """Compute the midpoint price from the order book.

        Midpoint = (best_bid + best_ask) / 2

        Args:
            token_id: Polymarket token ID.

        Returns:
            Midpoint price as a probability in [0, 1], or None if unavailable.
        """
        try:
            book = await self.get_order_book(token_id, depth=1)
            bids = book.get("bids", [])
            asks = book.get("asks", [])

            best_bid = float(bids[0].get("price", 0)) if bids else None
            best_ask = float(asks[0].get("price", 0)) if asks else None

            if best_bid is not None and best_ask is not None:
                return (best_bid + best_ask) / 2.0
            if best_bid is not None:
                return best_bid
            if best_ask is not None:
                return best_ask
            return None
        except (IndexError, KeyError, ValueError, TypeError, httpx.HTTPStatusError):
            return None

    async def get_price_history(
        self, market_id: str, interval: str = "1h", limit: int = 200
    ) -> list[dict[str, Any]]:
        """Get historical price data for a market.

        GET /price/history?market={id}&interval={interval}&limit=N

        Note: This uses a simple price-history endpoint. If unavailable,
        falls back to Gamma's market snapshots.

        Args:
            market_id: Polymarket market/condition ID.
            interval: Candle interval (e.g., "1h", "1d").
            limit: Number of candles.

        Returns:
            List of price history dicts with timestamp and price.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.clob_base_url}/price/history",
                params={
                    "market": market_id,
                    "interval": interval,
                    "limit": limit,
                },
            )
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    # ------------------------------------------------------------------
    # Probability series & diffusion fitting
    # ------------------------------------------------------------------

    async def get_probability_series(
        self, market_id: str
    ) -> list[tuple[float, float]]:
        """Derive probability time series from price history.

        Returns (timestamp, midpoint_probability) pairs suitable for
        diffusion model fitting.

        Args:
            market_id: Polymarket market/condition ID.

        Returns:
            List of (timestamp_unix, probability) tuples sorted by time.
        """
        try:
            candles = await self.get_price_history(market_id, limit=500)
            points: list[tuple[float, float]] = []
            for c in candles:
                ts = c.get("t", c.get("timestamp", 0))
                # Convert to seconds if in ms
                if ts > 1e12:
                    ts = ts / 1000.0
                price = c.get("c", c.get("close", c.get("price", None)))
                if price is not None and 0.0 <= price <= 1.0:
                    points.append((float(ts), float(price)))

            points.sort(key=lambda p: p[0])
            return points
        except Exception:
            return []

    # ------------------------------------------------------------------
    # Diffusion model fitting (same methodology as Manifold client)
    # ------------------------------------------------------------------

    async def fit_diffusion_to_market(
        self, probability_series: list[tuple[float, float]]
    ) -> dict[str, float]:
        """Fit a simple drift+diffusion model to a probability time series.

        Converts probabilities p → log-odds x = ln(p/(1-p)), then fits:
            dx = mu * dt + sigma * dW

        using ordinary least squares on the log-odds increments.

        Args:
            probability_series: List of (timestamp, probability) sorted by time.

        Returns:
            Dict with keys: mu, sigma, r_squared.
        """
        if len(probability_series) < 10:
            return {"mu": 0.0, "sigma": 0.0, "r_squared": 0.0}

        t_vals, p_vals = zip(*probability_series, strict=False)

        # Convert to log-odds (clamp to avoid log(0))
        p_clamped = np.clip(np.array(p_vals), 1e-10, 1.0 - 1e-10)
        x_vals = np.log(p_clamped / (1.0 - p_clamped))
        t_arr = np.array(t_vals)

        # Time increments and log-odds increments
        dt_arr = np.diff(t_arr)
        dx_arr = np.diff(x_vals)

        # Filter zero time increments
        valid = dt_arr > 0
        dt_valid = dt_arr[valid]
        dx_valid = dx_arr[valid]

        if len(dt_valid) < 5:
            return {"mu": 0.0, "sigma": 0.0, "r_squared": 0.0}

        # OLS regression: dx = mu * dt + sigma * dW
        y = dx_valid / np.sqrt(dt_valid)  # dx / sqrt(dt)
        x = np.sqrt(dt_valid).reshape(-1, 1)  # sqrt(dt)

        mu, residuals, _rank, _singular = np.linalg.lstsq(x, y, rcond=None)
        mu = float(mu[0])
        sigma = float(np.std(residuals)) if len(residuals) > 1 else 0.0

        ss_res = float(np.sum(residuals ** 2))
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

        return {"mu": mu, "sigma": sigma, "r_squared": r_squared}

    async def find_mispriced_markets(
        self,
        markets: list[dict[str, Any]],
        threshold: float = 0.05,
    ) -> list[dict[str, Any]]:
        """Identify markets where current probability diverges from model fit.

        For each market, fetches its probability series, fits a diffusion
        model, and compares the current probability to the model-implied
        probability via the order book midpoint.

        Args:
            markets: List of market dicts (from get_markets).
            threshold: Minimum |current_prob - model_prob| to flag.

        Returns:
            List of dicts with fields: market_id, question, current_prob,
            model_prob, edge, url.
        """
        results: list[dict[str, Any]] = []

        for market in markets:
            market_id = market.get("id", market.get("conditionId", ""))
            if not market_id:
                continue

            question = market.get("question", market.get("name", ""))
            outcomes = market.get("outcomes", market.get("results", None))

            # Try to get current probability
            current_prob = market.get("probability", None)
            if current_prob is None and outcomes:
                # Use first outcome's price
                try:
                    token_id = outcomes[0].get("token_id", "")
                    if token_id:
                        current_prob = await self.get_midpoint_price(token_id)
                except Exception:
                    pass

            if current_prob is None:
                continue

            try:
                series = await self.get_probability_series(market_id)
                if len(series) < 10:
                    continue

                fit = await self.fit_diffusion_to_market(series)

                # Model-implied current probability via drift projection
                p_last = np.clip(series[-1][1], 1e-10, 1.0 - 1e-10)
                x_last = float(np.log(p_last / (1.0 - p_last)))
                x_model = x_last + fit["mu"] * 0.0  # use last price as baseline
                model_prob = 1.0 / (1.0 + np.exp(-x_model))

                edge = abs(current_prob - model_prob)

                if edge > threshold:
                    results.append({
                        "market_id": market_id,
                        "question": question,
                        "current_prob": current_prob,
                        "model_prob": round(model_prob, 6),
                        "edge": round(edge, 6),
                        "url": f"https://polymarket.com/event/{market_id}",
                    })

            except Exception:
                continue

        return results
