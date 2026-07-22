"""Prediction-market API clients.

Provides async clients for:
  - Manifold Markets (manifold.markets)
  - Polymarket (polymarket.com)
"""

from diffuse.markets.manifold import ManifoldClient
from diffuse.markets.polymarket import PolymarketClient

__all__ = ["ManifoldClient", "PolymarketClient"]
