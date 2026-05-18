"""Cross-platform divergence detection for prediction markets.

Detects arbitrage opportunities by comparing a market's current probability
to a diffusion-model-implied fair probability. v1 supports Manifold only;
Polymarket integration planned for v2.
"""

from typing import Any

from diffuse.markets.manifold import ManifoldClient


class ArbitrageScanner:
    """Scans prediction markets for mispricing from diffusion-model fair value.

    Args:
        client: A ManifoldClient instance.
        markets: List of market dicts (or None to fetch internally).
    """

    def __init__(
        self,
        client: ManifoldClient,
        markets: list[dict[str, Any]] | None = None,
    ) -> None:
        self.client = client
        self.markets = markets or []
        self._scores: dict[str, float] = {}

    def score_market(self, market: dict[str, Any]) -> float:
        """Return the edge score for a market (0 = fair, >0 = potentially mispriced).

        The score is derived from the diffusion-model fit residual.
        Larger scores indicate greater divergence from model-implied probability.

        Args:
            market: Manifold market dict.

        Returns:
            Edge score float (higher = more opportunity).
        """
        market_id = market.get("id", "")
        return self._scores.get(market_id, 0.0)

    async def top_opportunities(self, n: int = 10) -> list[dict[str, Any]]:
        """Return the top N markets by edge score (descending).

        Runs the diffusion-model fitting and mispricing detection internally,
        then sorts results by edge score.

        Args:
            n: Number of top opportunities to return.

        Returns:
            List of market opportunity dicts sorted by edge descending.
        """
        markets = self.markets
        if not markets:
            # Fetch markets if not provided
            try:
                markets = await self.client.get_markets(limit=100)
            except Exception:
                return []

        # Find mispriced markets
        mispriced = await self.client.find_mispriced_markets(markets, threshold=0.0)

        # Store scores
        self._scores = {}
        for m in mispriced:
            self._scores[m["market_id"]] = m.get("edge", 0.0)

        # Sort by edge descending
        mispriced.sort(key=lambda x: x.get("edge", 0.0), reverse=True)

        return mispriced[:n]
