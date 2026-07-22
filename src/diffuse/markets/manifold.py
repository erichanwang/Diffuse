"""Manifold Markets API client.

Manifold has a free public REST API (no key required):
  Base URL: https://api.manifold.markets/v0

Provides async methods for fetching markets, bets, and analyzing
prediction-market probability time series via diffusion models.
"""

from typing import Any, cast

import httpx
import numpy as np

MANIFOLD_API_BASE = "https://api.manifold.markets/v0"


class ManifoldClient:
    """Async client for the Manifold Markets public API.

    Args:
        base_url: API base URL (defaults to MANIFOLD_API_BASE).
        timeout: Request timeout in seconds.
    """

    def __init__(
        self,
        base_url: str = MANIFOLD_API_BASE,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def get_markets(
        self, limit: int = 100, topic: str | None = None
    ) -> list[dict[str, Any]]:
        """Fetch list of markets.

        GET /markets?limit=N

        Args:
            limit: Maximum number of markets to return.
            topic: Optional topic filter slug.

        Returns:
            List of market objects as dicts.
        """
        params: dict[str, Any] = {"limit": limit}
        if topic is not None:
            params["topic"] = topic

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(f"{self.base_url}/markets", params=params)
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    async def get_market(self, market_id: str) -> dict[str, Any]:
        """Fetch full market detail including probability history.

        GET /market/{marketId}

        Args:
            market_id: Manifold market slug or ID.

        Returns:
            Market object as dict.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(f"{self.base_url}/market/{market_id}")
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())

    async def get_market_bets(self, market_id: str) -> list[dict[str, Any]]:
        """Fetch full bet history for a market.

        GET /bets?contractId={id}

        Args:
            market_id: Manifold market slug or ID.

        Returns:
            List of bet objects as dicts.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/bets",
                params={"contractId": market_id},
            )
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    async def search_markets(
        self, query: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Search markets by text query.

        GET /search-markets?term={query}&limit=N

        Args:
            query: Search term.
            limit: Maximum results.

        Returns:
            List of matching market objects.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/search-markets",
                params={"term": query, "limit": limit},
            )
            resp.raise_for_status()
            return cast(list[dict[str, Any]], resp.json())

    async def get_probability_series(
        self, market_id: str
    ) -> list[tuple[float, float]]:
        """Derive probability time series from bet history.

        For each bet, records (timestamp_unix, probability_after_bet)
        and returns sorted ascending by timestamp.

        This is an approximation — Manifold's probability is set by
        a constant-function market maker. The most recent bet at each
        time defines the probability at that time.

        Args:
            market_id: Manifold market slug or ID.

        Returns:
            List of (timestamp_unix, probability) tuples sorted by time.
        """
        bets = await self.get_market_bets(market_id)

        if not bets:
            return []

        points: list[tuple[float, float]] = []
        for bet in bets:
            ts = bet.get("createdTime", 0) / 1000.0  # ms → s
            prob = bet.get("probAfter", 0.5)
            if isinstance(prob, (int, float)) and 0.0 <= prob <= 1.0:
                points.append((ts, prob))

        # Sort by timestamp ascending
        points.sort(key=lambda p: p[0])
        return points

    # ------------------------------------------------------------------
    # Diffusion model fitting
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
        t_vals, p_vals = _unzip(probability_series)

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
        # E[dx/dt] = mu, Var[dx/sqrt(dt)] = sigma^2
        # Regress dx against dt: dx = mu * dt + epsilon
        # where epsilon ~ N(0, sigma^2 * dt)
        # Standardize: dx/sqrt(dt) = mu * sqrt(dt) + eta, eta ~ N(0, sigma^2)

        y = dx_valid / np.sqrt(dt_valid)  # dx / sqrt(dt)
        x = np.sqrt(dt_valid).reshape(-1, 1)  # sqrt(dt)

        # Solve: y = mu * X + eta
        mu, residuals, rank, singular = np.linalg.lstsq(x, y, rcond=None)

        mu = float(mu[0])
        sigma = float(np.std(residuals)) if len(residuals) > 1 else 0.0

        # R-squared
        ss_res = float(np.sum(residuals ** 2))
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

        return {"mu": mu, "sigma": sigma, "r_squared": r_squared}

    # ------------------------------------------------------------------
    # Mispricing detection
    # ------------------------------------------------------------------

    async def find_mispriced_markets(
        self,
        markets: list[dict[str, Any]],
        threshold: float = 0.05,
    ) -> list[dict[str, Any]]:
        """Identify markets where current probability diverges from model fit.

        For each market, fetches its probability series, fits a diffusion
        model, and compares the current probability to the model-implied
        probability.

        Args:
            markets: List of market dicts (from get_markets).
            threshold: Minimum |current_prob - model_prob| to flag.

        Returns:
            List of dicts with fields: market_id, question, current_prob,
            model_prob, edge, url.
        """
        results: list[dict[str, Any]] = []

        for market in markets:
            market_id = market.get("id", "")
            if not market_id:
                continue

            question = market.get("question", "")
            current_prob = market.get("probability")

            if current_prob is None:
                continue

            try:
                series = await self.get_probability_series(market_id)
                if len(series) < 10:
                    continue

                fit = await self.fit_diffusion_to_market(series)

                # Model-implied current probability: use drift projection
                # from the last observed log-odds x_last
                if series:
                    p_last = np.clip(series[-1][1], 1e-10, 1.0 - 1e-10)
                    x_last = float(np.log(p_last / (1.0 - p_last)))
                    t_last = series[-1][0]
                    t_now = series[-1][0]  # use latest timestamp
                    dt = t_now - t_last
                    x_model = x_last + fit["mu"] * dt
                    model_prob = 1.0 / (1.0 + np.exp(-x_model))
                else:
                    model_prob = current_prob

                edge = abs(current_prob - model_prob)

                if edge > threshold:
                    results.append({
                        "market_id": market_id,
                        "question": question,
                        "current_prob": current_prob,
                        "model_prob": round(model_prob, 6),
                        "edge": round(edge, 6),
                        "url": f"https://manifold.markets/{market.get('slug', market_id)}",
                    })

            except Exception:
                # Skip markets that error out (e.g., no bets)
                continue

        return results


def _unzip(
    pairs: list[tuple[float, float]],
) -> tuple[list[float], list[float]]:
    """Unzip a list of (a, b) tuples into two separate lists."""
    if not pairs:
        return [], []
    a_vals, b_vals = zip(*pairs, strict=False)
    return list(a_vals), list(b_vals)
