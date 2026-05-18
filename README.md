# diffuse

**Quantitative finance engine powered by heat equation PDE solvers.**

Diffuse prices options and analyzes prediction-market probabilities by solving the diffusion equation (the heat equation) numerically. The Black-Scholes PDE reduces exactly to the heat equation via a change of variables, enabling fast, accurate finite-difference pricing of European, American, and barrier options.

## Features

- **Three numerical schemes:** Crank-Nicolson (default, 2nd-order), FTCS (explicit), BTCS (implicit)
- **Option types:** European calls/puts, American puts, barrier options
- **Full Greeks:** Delta, Gamma, Theta, Vega, Rho via finite differences on the solution grid
- **Manifold Markets integration:** Fetch, search, and analyze prediction market probabilities with diffusion-model fitting
- **REST API:** FastAPI with JWT RS256 authentication and structured audit logging
- **CLI:** Click-based interface for pricing, Greeks, and market analysis
- **Docker:** Multi-stage build, runs as non-root user

---

## Installation

```bash
# Clone and install
git clone <repo-url> diffuse
cd diffuse
pip install -e .

# Or just install dependencies
pip install -r requirements.txt
```

## Quick Start — Python

```python
from diffuse.finance.greeks import compute_all_greeks

# Price a European call and get all Greeks in one call
greeks = compute_all_greeks(S0=100, K=100, r=0.05, q=0.0, sigma=0.2, T=1.0)

for name, value in greeks.items():
    print(f"{name:>6s}: {value:.10f}")
```

Output:
```
 delta: 0.6368306512
gamma: 0.0187618023
theta: -1.0907789103
 vega: 0.3752360448
  rho: 0.5325399913
```

## Quick Start — CLI

```bash
# Price a European call
diffuse price --S0 100 --K 100 --sigma 0.2 --T 1.0

# Price an American put
diffuse price --S0 90 --K 100 --sigma 0.3 --T 1.0 --type american_put

# Get Greeks as JSON
diffuse greeks --S0 100 --K 100 --sigma 0.2 --T 1.0 --json

# Search Manifold Markets
diffuse markets search "will bitcoin reach 100k"

# Find mispriced prediction markets
diffuse markets arb --limit 100 --threshold 0.03
```

---

## CLI Reference

### `diffuse price` — Price an option

```
diffuse price --S0 100 --K 100 --sigma 0.2 --T 1.0 [OPTIONS]

Options:
  --S0 FLOAT          Spot price (required)
  --K FLOAT           Strike price (required)
  --sigma FLOAT       Volatility, e.g. 0.2 = 20% (required)
  --T FLOAT           Time to expiry in years (required)
  --r FLOAT           Risk-free rate [default: 0.05]
  --q FLOAT           Dividend yield [default: 0.0]
  --type CHOICE       Option type: european_call | european_put |
                      american_put | barrier_call | barrier_put
                      [default: european_call]
  --scheme CHOICE     Numerical scheme: cn | ftcs | btcs [default: cn]
  --N-x INT           Spatial grid points [default: 501]
  --N-t INT           Time steps [default: 501]
  --json              Output as JSON
  --greeks            Also compute and display Greeks
```

### `diffuse greeks` — Compute Greeks

```
diffuse greeks --S0 100 --K 100 --sigma 0.2 --T 1.0 [OPTIONS]

Options:
  --S0, --K, --sigma, --T  (required)
  --r FLOAT           Risk-free rate [default: 0.05]
  --q FLOAT           Dividend yield [default: 0.0]
  --N-x, --N-t INT    Grid resolution [default: 501]
  --json              Output as JSON
```

### `diffuse markets` — Manifold Markets analysis

```
diffuse markets search <query>       Search markets by keyword
                        --limit INT  Max results [default: 20]
                        --json

diffuse markets list                 List recent markets
                        --limit INT  Max results [default: 50]
                        --topic TEXT Filter by topic slug
                        --json

diffuse markets show <market_id>     Show market details + probability history
                        --json

diffuse markets arb                  Find potentially mispriced markets
                        --limit INT  Markets to scan [default: 50]
                        --threshold FLOAT  Min edge to flag [default: 0.05]
                        --top INT    Top N to show [default: 10]
                        --json
```

### `diffuse serve` — Start API server

```
diffuse serve [--host 0.0.0.0] [--port 8000] [--reload]
```

---

## REST API

Start the server:

```bash
diffuse serve
# or
uvicorn diffuse.api.main:app --host 0.0.0.0 --port 8000
```

### Endpoints

All endpoints except `/health` and `/metrics` require a JWT Bearer token (RS256).

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/price` | Price an option (all types) — see schema below |
| `POST` | `/greeks` | Compute Greeks for European call |
| `GET`  | `/surface` | Retrieve a stored volatility surface |
| `GET`  | `/health` | Health check → `{"status": "ok", "version": "1.0.0"}` |
| `GET`  | `/metrics` | Prometheus metrics |

Interactive docs available at `http://localhost:8000/docs` (Swagger UI).

### POST `/price` — Request schema

```json
{
  "option_type": "european_call",
  "S0": 100.0,
  "K": 100.0,
  "r": 0.05,
  "q": 0.0,
  "sigma": 0.2,
  "T": 1.0,
  "scheme": "cn",
  "N_x": 501,
  "N_t": 501
}
```

Response:

```json
{
  "price": 10.4505835722,
  "greeks": {
    "delta": 0.6368306512,
    "gamma": 0.0187618023,
    "theta": -1.0907789103,
    "vega": 0.3752360448,
    "rho": 0.5325399913
  },
  "scheme_used": "cn",
  "courant_number": 0.499002,
  "request_id": "uuid-here"
}
```

---

## Docker

```bash
# Build and start all services (API + Postgres + Redis)
docker compose -f docker/docker-compose.yml up --build

# Or just the API
docker build -f docker/Dockerfile -t diffuse .
docker run -p 8000:8000 --env-file .env diffuse
```

The Docker image:
- Uses multi-stage build (python:3.12-slim)
- Runs as non-root user `diffuse` (uid=1000)
- Exposes port 8000
- Includes health check

---

## Configuration

All settings are loaded from environment variables (with `.env` file support for local dev). See `.env.example` for the full list.

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./diffuse.db` | Database connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `JWT_PUBLIC_KEY_PEM` | (required for API) | RS256 public key |
| `JWT_PRIVATE_KEY_PEM` | (required for API) | RS256 private key |
| `ALLOWED_ORIGINS` | `["http://localhost:3000"]` | CORS origins |
| `LOG_LEVEL` | `INFO` | Logging level |

Generate JWT keys:

```bash
bash scripts/generate_keys.sh
```

Then copy the contents of `public_key.pem` and `private_key.pem` into your `.env` file (never commit `*.pem` files).

---

## Development

```bash
pip install -r requirements-dev.txt

# Run tests with coverage
pytest tests/ -v --cov=src/diffuse --cov-report=term-missing

# Lint
ruff check src/

# Type check
mypy src/
```

---

## Architecture

```
src/diffuse/
├── solver/          # PDE solver: grid, schemes (FTCS/BTCS/CN), boundary, solver
├── finance/         # Finance layer: Black-Scholes transform, payoffs, Greeks
├── markets/         # Manifold Markets client + arbitrage scanner
├── api/             # FastAPI REST API (routes, auth, audit middleware)
├── cli/             # Click CLI
└── config.py        # Environment-based configuration
```

The pricing pipeline:  **BS params → heat transform → initial condition → PDE solve → inverse transform → option price + Greeks**

---

## License

Proprietary. All rights reserved.
