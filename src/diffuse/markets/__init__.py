"""Markets package — Prediction market API clients and arbitrage detection.

Provides async clients for:
  - Manifold Markets (manifold.markets)
  - Polymarket (polymarket.com)

Plus cross-market arbitrage scanning using diffusion model fitting.
"""

from diffuse.markets.manifold import ManifoldClient
from diffuse.markets.polymarket import PolymarketClient

__all__ = ["ManifoldClient", "PolymarketClient"]
