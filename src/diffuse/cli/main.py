"""Click-based CLI for batch option pricing, Greeks, and market analysis."""

import asyncio
import json
import logging
from collections.abc import Coroutine
from typing import Any, cast

import click

from diffuse.finance.greeks import (
    _interpolate_u,
    compute_all_greeks,
)
from diffuse.finance.payoffs import (
    american_put_apply_constraint,
    european_call_ic,
    european_put_ic,
)
from diffuse.finance.transform import (
    bs_to_heat_params,
    spot_to_x,
    time_to_tau,
    u_to_price,
)
from diffuse.markets.arb import ArbitrageScanner
from diffuse.markets.manifold import ManifoldClient
from diffuse.markets.polymarket import PolymarketClient
from diffuse.solver.boundary import DirichletBC, NeumannBC
from diffuse.solver.grid import UniformGrid
from diffuse.solver.solver import HeatSolver, SchemeStr

logger = logging.getLogger(__name__)

OPTION_TYPES = ["european_call", "european_put", "american_put", "barrier_call", "barrier_put"]


# ===========================================================================
# Helpers
# ===========================================================================

def _price_option(
    spot: float,
    strike: float,
    r: float,
    q: float,
    sigma: float,
    maturity: float,
    option_type: str,
    scheme: str = "cn",
    n_x: int = 501,
    n_t: int = 501,
) -> dict[str, Any]:
    """Price any supported option type and return price + metadata."""
    params = bs_to_heat_params(strike, r, q, sigma, maturity)
    tau_max = (sigma ** 2) * maturity / 2.0
    x_range = 6.0

    grid = UniformGrid(
        x_min=-x_range, x_max=x_range, n_x=n_x, maturity=tau_max, n_t=n_t,
    )

    # Initial condition
    is_call = "call" in option_type and "put" not in option_type
    if is_call:
        u0 = european_call_ic(grid.x_nodes, params)
    else:
        u0 = european_put_ic(grid.x_nodes, params)
    use_american = option_type == "american_put"

    # Boundary conditions
    bc: DirichletBC | NeumannBC
    if "barrier" in option_type:
        bc = DirichletBC(lambda tau: 0.0, lambda tau: 0.0)
    else:
        bc = NeumannBC()

    # Solve
    solver = HeatSolver(grid, scheme=cast(SchemeStr, scheme), bc=bc)
    u_grid = solver.solve(u0)

    # American early-exercise constraint
    if use_american:
        for t_idx in range(1, grid.N_t + 1):
            tau = grid.t_nodes[t_idx]
            u_grid[t_idx, :] = american_put_apply_constraint(
                u_grid[t_idx, :], grid.x_nodes, tau, params,
            )

    # Extract price via interpolation
    x0 = spot_to_x(spot, strike)
    tau0 = time_to_tau(0.0, maturity, sigma)
    u_interp = _interpolate_u(u_grid[-1, :], grid, x0)
    price = float(u_to_price(u_interp, x0, tau0, params))

    return {
        "price": price,
        "option_type": option_type,
        "scheme": scheme,
        "courant_number": solver.courant_number,
        "grid": grid,
        "u_grid": u_grid,
        "params": params,
    }


def _run_async[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine from sync Click command."""
    return asyncio.run(coro)


# ===========================================================================
# CLI Group
# ===========================================================================

@click.group()
@click.version_option(version="1.0.0", prog_name="diffuse")
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
def cli(verbose: bool) -> None:
    """diffuse — Heat-equation PDE option pricing & market analysis.

    Prices European, American, and barrier options using finite-difference
    numerical solvers for the Black-Scholes heat equation.

    \b
    Examples:
      diffuse price --S0 100 --K 100 --sigma 0.2 --T 1.0
      diffuse greeks --S0 100 --K 100 --sigma 0.2 --T 1.0
      diffuse markets search "will bitcoin"
      diffuse markets arb --limit 20
    """
    if verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.WARNING)


# ===========================================================================
# price
# ===========================================================================

@cli.command()
@click.option("--S0", "s0", type=float, required=True, help="Spot price")
@click.option("--K", "k", type=float, required=True, help="Strike price")
@click.option("--r", type=float, default=0.05, help="Risk-free rate (default: 0.05)")
@click.option("--q", type=float, default=0.0, help="Dividend yield (default: 0.0)")
@click.option("--sigma", type=float, required=True, help="Volatility (e.g., 0.2 = 20%)")
@click.option("--T", "t", type=float, required=True, help="Time to expiry in years")
@click.option(
    "--type", "option_type",
    type=click.Choice(OPTION_TYPES),
    default="european_call",
    help="Option type (default: european_call)",
)
@click.option(
    "--scheme",
    type=click.Choice(["cn", "ftcs", "btcs"]),
    default="cn",
    help="Numerical scheme (default: cn)",
)
@click.option("--N-x", "n_x", type=int, default=501, help="Spatial grid points (default: 501)")
@click.option("--N-t", "n_t", type=int, default=501, help="Time steps (default: 501)")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
@click.option("--greeks", "with_greeks", is_flag=True, help="Also compute and display Greeks")
def price_cmd(
    s0: float,
    k: float,
    r: float,
    q: float,
    sigma: float,
    t: float,
    option_type: str,
    scheme: str,
    n_x: int,
    n_t: int,
    as_json: bool,
    with_greeks: bool,
) -> None:
    """Price an option using the heat-equation PDE solver.

    \b
    Examples:
      diffuse price --S0 100 --K 100 --sigma 0.2 --T 1.0
      diffuse price --S0 100 --K 95 --sigma 0.3 --T 0.5 --type american_put
      diffuse price --S0 100 --K 100 --sigma 0.2 --T 1.0 --greeks --json
    """
    try:
        if not isinstance(s0, (int, float)) or s0 <= 0:
            raise click.BadParameter(f"Spot price must be positive, got {s0}", param_hint="--S0")
        if not isinstance(k, (int, float)) or k <= 0:
            raise click.BadParameter(f"Strike must be positive, got {k}", param_hint="--K")
        if not isinstance(sigma, (int, float)) or sigma <= 0:
            raise click.BadParameter(f"Sigma must be positive, got {sigma}", param_hint="--sigma")

        result = _price_option(
            spot=s0, strike=k, r=r, q=q, sigma=sigma, maturity=t,
            option_type=option_type, scheme=scheme, n_x=n_x, n_t=n_t,
        )

        output: dict[str, Any] = {
            "price": round(result["price"], 10),
            "option_type": result["option_type"],
            "scheme": result["scheme"],
            "courant_number": round(result["courant_number"], 6),
        }

        if with_greeks and option_type in ("european_call", "european_put"):
            greeks = compute_all_greeks(
                spot=s0, strike=k, r=r, q=q, sigma=sigma,
                maturity=t, n_x=n_x, n_t=n_t,
            )
            output["greeks"] = {k: round(v, 10) for k, v in greeks.items()}

        if as_json:
            click.echo(json.dumps(output, indent=2))
        else:
            label = option_type.replace("_", " ").title()
            click.echo(f"\n  {label}")
            click.echo(f"  {'─' * 40}")
            click.echo(f"  S0={s0}, K={k}, σ={sigma}, T={t}, r={r}, q={q}")
            click.echo(f"  Scheme: {scheme}  |  Nx={n_x}, Nt={n_t}")
            click.echo(f"  Courant number: {output['courant_number']:.6f}")
            click.echo(f"\n  Price: {output['price']:.10f}")

            if with_greeks and "greeks" in output:
                click.echo("\n  Greeks:")
                for name, val in output["greeks"].items():
                    click.echo(f"    {name:>6s}: {val:.10f}")
            click.echo()

    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


# ===========================================================================
# greeks
# ===========================================================================

@cli.command()
@click.option("--S0", "s0", type=float, required=True, help="Spot price")
@click.option("--K", "k", type=float, required=True, help="Strike price")
@click.option("--r", type=float, default=0.05, help="Risk-free rate (default: 0.05)")
@click.option("--q", type=float, default=0.0, help="Dividend yield (default: 0.0)")
@click.option("--sigma", type=float, required=True, help="Volatility")
@click.option("--T", "t", type=float, required=True, help="Time to expiry in years")
@click.option("--N-x", "n_x", type=int, default=501, help="Spatial grid points")
@click.option("--N-t", "n_t", type=int, default=501, help="Time steps")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def greeks_cmd(
    s0: float,
    k: float,
    r: float,
    q: float,
    sigma: float,
    t: float,
    n_x: int,
    n_t: int,
    as_json: bool,
) -> None:
    """Compute all five Greeks for a European call option.

    \b
    Uses bump-and-revalue (vega, rho) and finite differences on the
    solution grid (delta, gamma, theta) from the heat-equation solver.

    \b
    Example:
      diffuse greeks --S0 100 --K 100 --sigma 0.2 --T 1.0 --json
    """
    try:
        greeks = compute_all_greeks(
            spot=s0, strike=k, r=r, q=q, sigma=sigma,
            maturity=t, n_x=n_x, n_t=n_t,
        )

        if as_json:
            click.echo(json.dumps(
                {"parameters": {"S0": s0, "K": k, "r": r, "q": q, "sigma": sigma, "T": t},
                 "greeks": {k: round(v, 10) for k, v in greeks.items()}},
                indent=2,
            ))
        else:
            click.echo(f"\n  European Call Greeks  (S0={s0}, K={k}, σ={sigma}, T={t})")
            click.echo(f"  {'─' * 50}")
            for name, value in greeks.items():
                click.echo(f"    {name:>6s}: {value:.10f}")
            click.echo()

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


# ===========================================================================
# markets (subgroup)
# ===========================================================================

@cli.group()
def markets() -> None:
    """Prediction market analysis (Manifold & Polymarket).

    \b
    Subcommands:
      search   Search markets by keyword
      list     List recent markets
      show     Show market details and probability history
      arb      Find potentially mispriced markets
      poly     Polymarket-specific commands
    """
    pass


@markets.command("search")
@click.argument("query")
@click.option("--limit", type=int, default=20, help="Max results (default: 20)")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def markets_search(query: str, limit: int, as_json: bool) -> None:
    """Search Manifold Markets by keyword.

    \b
    Example:
      diffuse markets search "will bitcoin reach"
    """
    async def _run() -> list[dict[str, Any]]:
        client = ManifoldClient()
        return await client.search_markets(query, limit=limit)

    try:
        results = _run_async(_run())
        if as_json:
            click.echo(json.dumps(results, indent=2))
        else:
            click.echo(f"\n  Search results for: \"{query}\"")
            click.echo(f"  {'─' * 60}")
            for i, m in enumerate(results, 1):
                prob = m.get("probability", "N/A")
                if isinstance(prob, float):
                    prob = f"{prob:.1%}"
                click.echo(f"  {i:>3d}. [{prob}] {m.get('question', 'N/A')}")
                click.echo(f"       {m.get('url', '')}")
                if i < len(results):
                    click.echo()
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


@markets.command("list")
@click.option("--limit", type=int, default=50, help="Max markets to fetch (default: 50)")
@click.option("--topic", type=str, default=None, help="Filter by topic slug")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def markets_list(limit: int, topic: str | None, as_json: bool) -> None:
    """List recent Manifold Markets.

    \b
    Example:
      diffuse markets list --limit 20
      diffuse markets list --topic crypto --json
    """
    async def _run() -> list[dict[str, Any]]:
        client = ManifoldClient()
        return await client.get_markets(limit=limit, topic=topic)

    try:
        results = _run_async(_run())
        if as_json:
            click.echo(json.dumps(results, indent=2))
        else:
            label = "Recent Markets" if not topic else f"Markets (topic: {topic})"
            click.echo(f"\n  {label}")
            click.echo(f"  {'─' * 60}")
            for i, m in enumerate(results, 1):
                prob = m.get("probability", "N/A")
                if isinstance(prob, float):
                    prob = f"{prob:.1%}"
                vol = m.get("volume24Hours", 0)
                click.echo(f"  {i:>3d}. [{prob}] {m.get('question', 'N/A')}")
                click.echo(f"       24h vol: {vol}  |  {m.get('url', '')}")
                if i < len(results):
                    click.echo()
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


@markets.command("show")
@click.argument("market_id")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def markets_show(market_id: str, as_json: bool) -> None:
    """Show market details and probability history.

    \b
    Example:
      diffuse markets show <market-slug-or-id>
    """
    async def _run() -> tuple[
        dict[str, Any], list[tuple[float, float]], dict[str, float]
    ]:
        client = ManifoldClient()
        market = await client.get_market(market_id)
        series = await client.get_probability_series(market_id)
        fit = await client.fit_diffusion_to_market(series) if len(series) >= 10 else {}
        return market, series, fit

    try:
        market, series, fit = _run_async(_run())

        if as_json:
            click.echo(json.dumps({
                "market": market,
                "probability_series": [{"t": ts, "p": p} for ts, p in series],
                "diffusion_fit": fit,
            }, indent=2))
        else:
            prob = market.get("probability", "N/A")
            if isinstance(prob, float):
                prob = f"{prob:.1%}"
            click.echo(f"\n  {market.get('question', 'N/A')}")
            click.echo(f"  {'─' * 60}")
            click.echo(f"  Probability: {prob}")
            click.echo(f"  Volume 24h:  {market.get('volume24Hours', 'N/A')}")
            click.echo(f"  URL:         {market.get('url', '')}")
            click.echo(f"  Data points: {len(series)}")

            if fit:
                click.echo("\n  Diffusion Model Fit (log-odds):")
                click.echo(f"    μ (drift):   {fit['mu']:.8f}")
                click.echo(f"    σ (vol):     {fit['sigma']:.8f}")
                click.echo(f"    R²:          {fit['r_squared']:.4f}")
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


@markets.command("arb")
@click.option("--limit", type=int, default=50, help="Markets to scan (default: 50)")
@click.option("--threshold", type=float, default=0.05, help="Min edge to flag (default: 0.05)")
@click.option("--top", type=int, default=10, help="Top N opportunities to show (default: 10)")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def markets_arb(limit: int, threshold: float, top: int, as_json: bool) -> None:
    """Find potentially mispriced prediction markets.

    \b
    Compares Manifold's current probability to a diffusion-model-implied
    fair probability. Markets with |current - model| > threshold are flagged.

    \b
    Example:
      diffuse markets arb --limit 100 --threshold 0.03 --top 15
    """
    async def _run() -> list[dict[str, Any]]:
        client = ManifoldClient()
        markets = await client.get_markets(limit=limit)
        scanner = ArbitrageScanner(client, markets)
        return await scanner.top_opportunities(n=top)

    try:
        opportunities = _run_async(_run())

        # Filter by threshold
        opportunities = [o for o in opportunities if o.get("edge", 0) > threshold]

        if as_json:
            click.echo(json.dumps(opportunities, indent=2))
        else:
            if not opportunities:
                click.echo(f"\n  No mispriced markets found above threshold {threshold:.1%}.\n")
                return

            click.echo(f"\n  Top Arbitrage Opportunities  (threshold > {threshold:.1%})")
            click.echo(f"  {'─' * 60}")
            for i, o in enumerate(opportunities, 1):
                edge = o.get("edge", 0)
                cur = o.get("current_prob", 0)
                mod = o.get("model_prob", 0)
                click.echo(
                    f"  {i:>3d}. Edge: {edge:+.3%}  |  "
                    f"Current: {cur:.1%}  →  Model: {mod:.1%}"
                )
                click.echo(f"       {o.get('question', 'N/A')}")
                click.echo(f"       {o.get('url', '')}")
                if i < len(opportunities):
                    click.echo()
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


# ===========================================================================
# poly (Polymarket commands)
# ===========================================================================

@markets.group()
def poly() -> None:
    """Polymarket-specific analysis commands.

    \b
    Subcommands:
      list     List recent Polymarket markets
      show     Show market details and order book
      arb      Find mispriced Polymarket markets
    """
    pass


@poly.command("list")
@click.option("--limit", type=int, default=20, help="Max markets (default: 20)")
@click.option("--tag", type=str, default=None, help="Filter by tag (e.g., crypto, sports)")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def poly_list(limit: int, tag: str | None, as_json: bool) -> None:
    """List Polymarket markets.

    \b
    Example:
      diffuse markets poly list --limit 20
      diffuse markets poly list --tag crypto --json
    """
    async def _run() -> list[dict[str, Any]]:
        client = PolymarketClient()
        return await client.get_markets(limit=limit, tag=tag)

    try:
        results = _run_async(_run())
        if as_json:
            click.echo(json.dumps(results, indent=2))
        else:
            click.echo("\n  Polymarket Markets")
            click.echo(f"  {'─' * 60}")
            for i, m in enumerate(results, 1):
                name = m.get("name", m.get("question", "N/A"))
                click.echo(f"  {i:>3d}. {name}")
                click.echo(f"       ID: {m.get('id', m.get('conditionId', 'N/A'))}")
                if i < len(results):
                    click.echo()
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


@poly.command("show")
@click.argument("market_id")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def poly_show(market_id: str, as_json: bool) -> None:
    """Show Polymarket market details and order book.

    \b
    Example:
      diffuse markets poly show <condition-id>
    """
    async def _run() -> tuple[
        dict[str, Any], list[tuple[float, float]], dict[str, float]
    ]:
        client = PolymarketClient()
        market = await client.get_market(market_id)
        series = await client.get_probability_series(market_id)
        fit = await client.fit_diffusion_to_market(series) if len(series) >= 10 else {}
        return market, series, fit

    try:
        market, series, fit = _run_async(_run())

        if as_json:
            click.echo(json.dumps({
                "market": market,
                "probability_series": [{"t": ts, "p": p} for ts, p in series],
                "diffusion_fit": fit,
            }, indent=2))
        else:
            name = market.get("name", market.get("question", "N/A"))
            click.echo(f"\n  {name}")
            click.echo(f"  {'─' * 60}")
            click.echo(f"  Market ID:   {market_id}")
            click.echo(f"  Data points: {len(series)}")

            if fit:
                click.echo("\n  Diffusion Model Fit (log-odds):")
                click.echo(f"    μ (drift):   {fit['mu']:.8f}")
                click.echo(f"    σ (vol):     {fit['sigma']:.8f}")
                click.echo(f"    R²:          {fit['r_squared']:.4f}")
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


@poly.command("arb")
@click.option("--limit", type=int, default=50, help="Markets to scan (default: 50)")
@click.option("--threshold", type=float, default=0.05, help="Min edge to flag (default: 0.05)")
@click.option("--top", type=int, default=10, help="Top N opportunities (default: 10)")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def poly_arb(limit: int, threshold: float, top: int, as_json: bool) -> None:
    """Find mispriced Polymarket markets using diffusion model.

    \b
    Example:
      diffuse markets poly arb --limit 30 --threshold 0.03
    """
    async def _run() -> list[dict[str, Any]]:
        client = PolymarketClient()
        markets = await client.get_markets(limit=limit)
        scanner = ArbitrageScanner(client, markets)
        return await scanner.top_opportunities(n=top)

    try:
        opportunities = _run_async(_run())
        opportunities = [o for o in opportunities if o.get("edge", 0) > threshold]

        if as_json:
            click.echo(json.dumps(opportunities, indent=2))
        else:
            if not opportunities:
                click.echo(f"\n  No mispriced markets found above threshold {threshold:.1%}.\n")
                return

            click.echo(f"\n  Polymarket Arbitrage Opportunities  (threshold > {threshold:.1%})")
            click.echo(f"  {'─' * 60}")
            for i, o in enumerate(opportunities, 1):
                edge = o.get("edge", 0)
                cur = o.get("current_prob", 0)
                mod = o.get("model_prob", 0)
                click.echo(
                    f"  {i:>3d}. Edge: {edge:+.3%}  |  "
                    f"Current: {cur:.1%}  →  Model: {mod:.1%}"
                )
                click.echo(f"       {o.get('question', 'N/A')}")
                click.echo(f"       {o.get('url', '')}")
                if i < len(opportunities):
                    click.echo()
            click.echo()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


# ===========================================================================
# serve
# ===========================================================================

@cli.command()
@click.option("--host", type=str, default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
@click.option("--port", type=int, default=8000, help="Bind port (default: 8000)")
@click.option("--reload", is_flag=True, help="Enable auto-reload (development only)")
def serve(host: str, port: int, reload: bool) -> None:
    """Start the diffuse REST API server.

    \b
    Example:
      diffuse serve
      diffuse serve --host 127.0.0.1 --port 3000 --reload
    """
    try:
        import uvicorn
        click.echo(f"\n  Starting diffuse API server on http://{host}:{port}")
        click.echo(f"  Health check: http://{host}:{port}/health")
        click.echo(f"  API docs:     http://{host}:{port}/docs\n")
        uvicorn.run(
            "diffuse.api.main:app",
            host=host,
            port=port,
            reload=reload,
            log_level="info",
        )
    except ImportError:
        click.echo("Error: uvicorn not installed. Run: pip install uvicorn[standard]", err=True)
        raise SystemExit(1)


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":
    cli()
