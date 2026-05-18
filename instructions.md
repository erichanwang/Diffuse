# INSTRUCTIONS.md
## Agent Playbook — Heat Equation Quant Engine

> Hand this file to **Claude Code** (or any agentic coding assistant).  
> It contains everything needed to scaffold, implement, and verify the project end-to-end.

---

## 0. How to Use This File

```bash
# Install Claude Code if not already installed
npm install -g @anthropic-ai/claude-code

# Launch in the project root
claude
```

Then paste or reference this file. The agent will execute the tasks in order.

---

## 1. Project Bootstrap

### 1.1 Directory Structure to Create

```
heat-quant/
├── .env.example                  # placeholder secrets — NEVER real values
├── .gitignore
├── README.md
├── PRD.md
├── INSTRUCTIONS.md
├── pyproject.toml                # or setup.cfg
├── requirements.txt
├── requirements-dev.txt
├── requirements.lock             # pinned
│
├── src/
│   └── heatquant/
│       ├── __init__.py
│       ├── solver/
│       │   ├── __init__.py
│       │   ├── grid.py           # spatial/temporal grid
│       │   ├── schemes.py        # FTCS, BTCS, Crank-Nicolson
│       │   ├── boundary.py       # Dirichlet, Neumann, Robin BCs
│       │   └── solver.py         # orchestrator
│       ├── finance/
│       │   ├── __init__.py
│       │   ├── transform.py      # BS PDE → heat equation & back
│       │   ├── payoffs.py        # European, American, Barrier
│       │   ├── greeks.py         # finite-diff Greeks on solution grid
│       │   └── calibrate.py      # Dupire local vol
│       ├── api/
│       │   ├── __init__.py
│       │   ├── main.py           # FastAPI app
│       │   ├── auth.py           # JWT RS256 middleware
│       │   ├── routes/
│       │   │   ├── price.py
│       │   │   ├── greeks.py
│       │   │   └── surface.py
│       │   ├── schemas.py        # Pydantic request/response models
│       │   └── audit.py          # structured audit logging
│       ├── cli/
│       │   ├── __init__.py
│       │   └── main.py           # Click CLI
│       └── config.py             # settings loaded from env vars only
│
├── tests/
│   ├── unit/
│   │   ├── test_grid.py
│   │   ├── test_schemes.py
│   │   ├── test_transform.py
│   │   ├── test_payoffs.py
│   │   └── test_greeks.py
│   ├── integration/
│   │   ├── test_api_price.py
│   │   └── test_calibration.py
│   └── conftest.py
│
├── notebooks/
│   └── 01_heat_equation_demo.ipynb
│
├── scripts/
│   ├── generate_keys.sh          # generate RS256 key pair locally
│   └── run_security_scan.sh
│
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── security.yml
│
└── docker/
    ├── Dockerfile
    └── docker-compose.yml
```

### 1.2 Agent Command

```
Create the full directory structure above. Initialize a git repo.
Create all __init__.py files. Do not add any secrets anywhere.
```

---

## 2. Core Math — What to Implement

### 2.1 The Heat Equation

The dimensionless 1-D heat equation:

```
∂u/∂τ = ∂²u/∂x²
```

Parameters:
- `u(x, τ)` — solution (transformed option price)
- `x ∈ [x_min, x_max]` — log-moneyness space
- `τ ∈ [0, T/2*σ²]` — rescaled time

### 2.2 Black-Scholes → Heat Equation Transform

```python
# In src/heatquant/finance/transform.py

def bs_to_heat(S, K, r, q, sigma, T):
    """
    Change of variables:
      x = ln(S/K) + (r - q - sigma²/2) * t
      τ = sigma² * (T - t) / 2
      u = C * exp(a*x + b*τ) / K
    where a = 0.5 - (r-q)/sigma², b = -((r-q)/sigma² - 0.5)² - 2r/sigma²
    Returns (x_grid, tau_grid, transform_params)
    """
    ...

def heat_to_price(u, x, tau, K, r, q, sigma, T, transform_params):
    """Inverse transform back to option price in (S, t) space."""
    ...
```

### 2.3 Numerical Schemes (implement all three)

**FTCS (explicit) — in `schemes.py`:**
```
u[j, n+1] = u[j, n] + r*(u[j+1,n] - 2*u[j,n] + u[j-1,n])
r = Δτ / Δx²   # must satisfy r ≤ 0.5 for stability
```

**BTCS (implicit) — tridiagonal system:**
```
-r*u[j-1,n+1] + (1+2r)*u[j,n+1] - r*u[j+1,n+1] = u[j,n]
Solve with scipy.linalg.solve_banded or Thomas algorithm
```

**Crank-Nicolson (default — unconditionally stable):**
```
Combines FTCS and BTCS with θ=0.5
LHS: tridiagonal  A * u^{n+1} = B * u^n  RHS
Solve at each time step
```

### 2.4 Boundary Conditions

```python
# boundary.py
class DirichletBC:
    """Fixed value at boundary: u(x_min) = g_left(τ), u(x_max) = g_right(τ)"""

class NeumannBC:
    """Fixed derivative: ∂u/∂x = 0 at boundary (used for far-field)"""

# For European call in heat space:
#   u(x→-∞, τ) = 0
#   u(x→+∞, τ) → exp(a*x + b*τ + x) — exp(a*x + b*τ)  (far-field)
```

### 2.5 American Options — Penalty Method

```python
# At each time step after the linear solve, apply:
u[j] = max(u[j], intrinsic_value_transformed[j])
# This enforces the early exercise constraint
# Iterate with PSOR for accuracy, or use simple max projection
```

### 2.6 Greeks via Finite Differences on the Grid

```python
# greeks.py
# Delta = ∂C/∂S  ≈ (C(S+ε) - C(S-ε)) / (2ε)  — read directly from price grid
# Gamma = ∂²C/∂S² ≈ (C(S+ε) - 2C(S) + C(S-ε)) / ε²
# Theta = -∂C/∂t  — backward difference across time slices
# Vega  — bump sigma by 1%, re-solve, finite diff
# Rho   — bump r by 1bp, re-solve, finite diff
```

---

## 3. API Implementation

### 3.1 FastAPI App (`api/main.py`)

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .auth import JWTBearer
from .routes import price, greeks, surface
from .audit import AuditMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="HeatQuant API", version="1.0.0")

# Security middleware
app.add_middleware(AuditMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, ...)

# Routes — all protected
app.include_router(price.router, prefix="/price", dependencies=[Depends(JWTBearer())])
app.include_router(greeks.router, prefix="/greeks", dependencies=[Depends(JWTBearer())])
app.include_router(surface.router, prefix="/surface", dependencies=[Depends(JWTBearer())])

# Metrics
Instrumentator().instrument(app).expose(app)
```

### 3.2 JWT Auth (`api/auth.py`)

```python
# Use RS256 (asymmetric) — public key to verify, private key to sign
# Private key: loaded from env var PRIVATE_KEY_PEM — NEVER from file in repo
# Token expiry: 15 minutes
# Refresh: separate endpoint, token stored in Redis with TTL
```

### 3.3 Pydantic Schemas (`api/schemas.py`)

```python
class PricingRequest(BaseModel):
    option_type: Literal["european_call", "european_put", "american_call", "american_put", "barrier_call", "barrier_put"]
    S0: float = Field(..., gt=0, description="Spot price")
    K: float = Field(..., gt=0, description="Strike")
    r: float = Field(..., ge=-0.1, le=0.5)
    q: float = Field(0.0, ge=0, le=0.5)
    sigma: float = Field(..., gt=0, le=5.0)
    T: float = Field(..., gt=0, le=50.0)
    scheme: Literal["cn", "ftcs", "btcs"] = "cn"
    N_x: int = Field(500, ge=50, le=5000)
    N_t: int = Field(500, ge=50, le=5000)

    @validator("*", pre=True)
    def no_nan_inf(cls, v):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            raise ValueError("NaN/Inf not allowed")
        return v
```

---

## 4. Configuration & Secrets

### 4.1 `config.py` — Load Everything from Environment

```python
from pydantic import BaseSettings

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str             # e.g. postgresql+asyncpg://...
    REDIS_URL: str

    # Auth
    JWT_PUBLIC_KEY_PEM: str       # RS256 public key
    JWT_PRIVATE_KEY_PEM: str      # RS256 private key (sign tokens)
    JWT_ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

    # CORS
    ALLOWED_ORIGINS: list[str] = ["https://yourdomain.com"]

    # Logging
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"         # for local dev only; prod uses vault/env injection
```

### 4.2 `.env.example` (commit this — no real values)

```
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/heatquant
REDIS_URL=redis://localhost:6379/0
JWT_PUBLIC_KEY_PEM=<paste-public-key-here>
JWT_PRIVATE_KEY_PEM=<paste-private-key-here>
ALLOWED_ORIGINS=["http://localhost:3000"]
LOG_LEVEL=INFO
```

### 4.3 Generate Keys Locally

```bash
# scripts/generate_keys.sh
openssl genrsa -out private_key.pem 2048
openssl rsa -in private_key.pem -pubout -out public_key.pem
# Export as single-line env vars (replace newlines with \n)
echo "JWT_PRIVATE_KEY_PEM=$(cat private_key.pem | tr '\n' '|' | sed 's/|/\\n/g')"
# Add to .env — never commit private_key.pem
```

---

## 5. Testing Requirements

### 5.1 Unit Tests — All Must Pass

```python
# test_schemes.py
def test_cn_european_call_vs_analytic():
    """Crank-Nicolson price must be within 0.01% of Black-Scholes analytic."""
    price_numerical = solve_european_call(S0=100, K=100, r=0.05, sigma=0.2, T=1.0, scheme="cn")
    price_analytic = black_scholes_call(S=100, K=100, r=0.05, sigma=0.2, T=1.0)
    assert abs(price_numerical - price_analytic) / price_analytic < 0.0001

def test_stability_ftcs():
    """FTCS should raise ValueError if courant number > 0.5."""
    ...

def test_american_call_ge_european():
    """American call price ≥ European call price always."""
    ...

def test_put_call_parity():
    """C - P = S*exp(-q*T) - K*exp(-r*T) within tolerance."""
    ...

def test_greeks_delta_bounds():
    """Delta of call in [0, 1], put in [-1, 0]."""
    ...
```

### 5.2 Integration Tests

```python
# test_api_price.py
def test_price_endpoint_requires_auth():
    response = client.post("/price", json={...})
    assert response.status_code == 401

def test_price_endpoint_valid_token():
    token = create_test_token()
    response = client.post("/price", json={...}, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "price" in response.json()

def test_invalid_inputs_rejected():
    """NaN sigma, negative S0, etc. must return 422."""
    ...
```

### 5.3 Run Tests

```bash
pytest tests/ -v --cov=src/heatquant --cov-report=term-missing --cov-fail-under=90
```

---

## 6. CI/CD (`.github/workflows/ci.yml`)

```yaml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r requirements-dev.txt
      - run: ruff check src/ tests/
      - run: mypy src/
      - run: pytest tests/ --cov=src/heatquant --cov-fail-under=90

  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install pip-audit safety
      - run: pip-audit
      - run: safety check -r requirements.txt
```

---

## 7. Agent Task List

Tell the agent to complete tasks in this order:

```
TASK 1: Scaffold the full directory structure from Section 1.1.
         Initialize git. Create .gitignore (include .env, *.pem, __pycache__).

TASK 2: Implement src/heatquant/solver/grid.py
         - UniformGrid class: x_min, x_max, N_x, T, N_t
         - Properties: dx, dt, x_nodes, t_nodes

TASK 3: Implement src/heatquant/solver/schemes.py
         - ftcs_step(u, r): explicit step, raise ValueError if r > 0.5
         - btcs_step(u, r): Thomas algorithm for tridiagonal
         - cn_step(u, r): Crank-Nicolson step
         - All return updated u array (numpy)

TASK 4: Implement src/heatquant/solver/boundary.py
         - DirichletBC and NeumannBC classes
         - apply(u, tau) method

TASK 5: Implement src/heatquant/solver/solver.py
         - HeatSolver class: takes grid, scheme, BC objects
         - solve() → returns full u[x, tau] array

TASK 6: Implement src/heatquant/finance/transform.py
         - bs_to_heat_params(K, r, q, sigma, T)
         - apply_transform(S_grid, t_grid, params)
         - inverse_transform(u_grid, x_grid, tau_grid, params)

TASK 7: Implement src/heatquant/finance/payoffs.py
         - european_call_payoff(x, params), european_put_payoff(...)
         - american_call_payoff(...) with PSOR enforcement
         - barrier_payoff(...) with knock-out BC

TASK 8: Implement src/heatquant/finance/greeks.py
         - compute_all_greeks(solution_grid, grid, params)
         - Returns dict with delta, gamma, theta, vega, rho

TASK 9: Write all unit tests in tests/unit/. Run pytest. Fix until all pass.

TASK 10: Implement src/heatquant/config.py using pydantic BaseSettings.

TASK 11: Implement src/heatquant/api/auth.py
          - RS256 JWT verification middleware
          - Load public key from env var JWT_PUBLIC_KEY_PEM only

TASK 12: Implement src/heatquant/api/schemas.py — Pydantic models with validation.

TASK 13: Implement src/heatquant/api/audit.py
          - Starlette middleware
          - Log {timestamp, user_id, inputs_sha256, result_sha256, latency_ms} as JSON

TASK 14: Implement src/heatquant/api/routes/price.py, greeks.py, surface.py.

TASK 15: Implement src/heatquant/api/main.py — wire everything together.

TASK 16: Write integration tests in tests/integration/. Run pytest. Fix until pass.

TASK 17: Create .env.example with placeholder values. Confirm .env is in .gitignore.

TASK 18: Create scripts/generate_keys.sh.

TASK 19: Create .github/workflows/ci.yml and security.yml.

TASK 20: Create docker/Dockerfile and docker-compose.yml.
          - Multi-stage build (builder + runtime)
          - Non-root user in runtime stage
          - No secrets baked into image

TASK 21: Create notebooks/01_heat_equation_demo.ipynb
          - Show heat equation solution visually
          - Compare CN vs FTCS vs BTCS convergence
          - Price a European call and show Greeks surface

TASK 22: Final check — run:
          ruff check src/ tests/
          mypy src/
          pytest tests/ -v --cov=src/heatquant --cov-fail-under=90
          pip-audit
```

---

## 8. Security Checklist (Agent Must Verify)

Before declaring done, the agent must confirm:

- [ ] `grep -r "password\|secret\|key" src/` returns no hardcoded values
- [ ] `.env` is listed in `.gitignore`
- [ ] All API routes return 401 without valid JWT
- [ ] Invalid inputs (NaN, Inf, out-of-range) return 422 not 500
- [ ] `pip-audit` returns 0 critical vulnerabilities
- [ ] No `print()` statements that could leak sensitive data (use `logging`)
- [ ] Docker image runs as non-root user
- [ ] CORS `allow_origins` is not `["*"]` in production config

---

## 9. Useful References

| Topic | Link |
|-------|-------|
| Claude Code docs | https://docs.claude.com/en/docs/claude-code/overview |
| Black-Scholes PDE → Heat Equation | Wilmott, "Paul Wilmott on Quantitative Finance" Ch. 5 |
| Crank-Nicolson stability | Strikwerda, "Finite Difference Schemes and PDEs" |
| FastAPI security | https://fastapi.tiangolo.com/tutorial/security/ |
| Pydantic v2 | https://docs.pydantic.dev/latest/ |
| OWASP Top 10 | https://owasp.org/www-project-top-ten/ |