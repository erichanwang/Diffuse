# Product Requirements Document (PRD)
## Heat Equation PDE — Quantitative Finance Engine

**Version:** 1.0.0  
**Status:** Draft  
**Owner:** Quant Engineering  
**Last Updated:** 2026-05-17

---

## 1. Executive Summary

Build a production-grade quantitative finance engine that solves option pricing and risk problems via the **heat equation PDE** (the Black-Scholes PDE reduces exactly to the heat equation after change of variables). The system must be numerically stable, auditable, and secure enough to run in a regulated financial environment.

---

## 2. Problem Statement

Black-Scholes and its extensions (local vol, stochastic vol) all reduce to parabolic PDEs of the heat-equation family:

```
∂u/∂τ = ∂²u/∂x²          (dimensionless heat equation)
```

After the substitution `S = Ke^x`, `t = T − 2τ/σ²`, the BS PDE becomes exactly this. Finite-difference solvers for this equation produce option prices, Greeks, and implied-vol surfaces faster and more flexibly than closed-form or Monte Carlo alone.

---

## 3. Goals & Non-Goals

### Goals
- Solve the 1-D and 2-D heat equation with Dirichlet / Neumann / mixed BCs
- Price European, American (free-boundary), and barrier options
- Compute full Greek surface (Delta, Gamma, Theta, Vega, Rho)
- Support Crank-Nicolson, explicit FTCS, and implicit BTCS schemes
- Calibrate local volatility surface from market data (Dupire formula)
- REST API with authenticated endpoints for pricing queries
- CLI for batch runs and backtests

### Non-Goals
- Real-time market data ingestion (out of scope v1)
- Exotic multi-asset correlation (v2)
- GPU acceleration (v2)

---

## 4. Functional Requirements

| ID | Requirement |
|----|-------------|
| FR-01 | Solve `u_t = α·u_xx` on `[x_min, x_max] × [0, T]` with configurable BCs |
| FR-02 | Transform BS PDE to heat equation and back for any European payoff |
| FR-03 | American option: solve free-boundary via PSOR or penalty method |
| FR-04 | Barrier option: enforce knock-in/knock-out BCs at barrier nodes |
| FR-05 | Output: price surface, Greeks grid, convergence diagnostics |
| FR-06 | Calibrate σ_local(S,t) from input vol surface via Dupire PDE |
| FR-07 | REST API: `POST /price`, `POST /greeks`, `GET /surface/{id}` |
| FR-08 | All API endpoints require JWT auth; secrets stored in env vars |
| FR-09 | Audit log every pricing request (timestamp, inputs hash, result) |
| FR-10 | CLI: `python -m heatquant price --config config.yaml` |

---

## 5. Non-Functional Requirements

| Category | Requirement |
|----------|-------------|
| **Performance** | 1-D solve < 50 ms for 1000×1000 grid; 2-D < 2 s |
| **Accuracy** | Price within 0.01% of analytic BS for European vanilla |
| **Security** | OWASP Top 10 addressed; no secrets in source; JWT RS256 |
| **Reliability** | 99.9% uptime SLA; graceful degradation on bad inputs |
| **Observability** | Structured JSON logs; Prometheus metrics endpoint |
| **Compliance** | Full input/output audit trail; tamper-evident logs |

---

## 6. System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     Client Layer                        │
│            CLI / REST API / Jupyter Notebook            │
└──────────────────────┬──────────────────────────────────┘
                       │  JWT Auth
┌──────────────────────▼──────────────────────────────────┐
│                   API Gateway (FastAPI)                  │
│         /price  /greeks  /surface  /health  /metrics    │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│               Pricing Engine (Core)                     │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  PDE Solver  │  │  Calibrator  │  │ Greeks Engine│  │
│  │  (CN / FTCS  │  │  (Dupire LV) │  │ (finite diff │  │
│  │   / BTCS)    │  │              │  │  on solution)│  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐                     │
│  │  Payoff Lib  │  │  BC Factory  │                     │
│  │  (Euro/Amer/ │  │  (Dirichlet/ │                     │
│  │   Barrier)   │  │   Neumann)   │                     │
│  └──────────────┘  └──────────────┘                     │
└──────────────────────┬──────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│                  Data / Storage Layer                   │
│         PostgreSQL (audit logs)  │  Redis (cache)       │
└─────────────────────────────────────────────────────────┘
```

---

## 7. Security Requirements

### 7.1 Authentication & Authorization
- All API routes require `Authorization: Bearer <JWT>` (RS256, 15-min expiry)
- Refresh tokens stored server-side; revocation list in Redis
- Role-based access: `viewer` (GET only), `trader` (POST price/greeks), `admin` (calibrate, manage)

### 7.2 Secrets Management
- Zero secrets in source code or config files checked into VCS
- Secrets injected via environment variables or a vault (HashiCorp Vault / AWS Secrets Manager)
- `.env` files in `.gitignore`; `.env.example` with placeholder values only

### 7.3 Input Validation
- All numeric inputs validated (range, type, NaN/Inf rejection) before touching solver
- Pydantic models enforce schema on every API request
- Rate limiting: 100 req/min per token

### 7.4 Audit Logging
- Every pricing call logged: `{timestamp, user_id, inputs_hash(SHA-256), result_hash, latency_ms}`
- Logs shipped to append-only store (Loki / CloudWatch); no DELETE permission for app user
- PII never logged (no raw email / account IDs beyond opaque user_id)

### 7.5 Dependency Security
- `pip-audit` and `safety` run in CI on every PR
- Dependencies pinned in `requirements.lock`; Dependabot enabled

### 7.6 Network
- TLS 1.3 minimum on all endpoints
- Internal services communicate over mTLS
- CORS restricted to known origins in production

---

## 8. Data Model

```python
# Pricing Request
{
  "option_type": "european_call" | "european_put" | "american_call" | ... ,
  "S0": float,          # spot price
  "K": float,           # strike
  "r": float,           # risk-free rate
  "q": float,           # dividend yield
  "sigma": float,       # volatility (or "surface" for local vol)
  "T": float,           # time to expiry (years)
  "scheme": "cn" | "ftcs" | "btcs",
  "N_x": int,           # spatial grid points
  "N_t": int,           # time steps
  "boundary": {...}     # optional BC overrides
}

# Pricing Response
{
  "price": float,
  "greeks": {
    "delta": float, "gamma": float,
    "theta": float, "vega": float, "rho": float
  },
  "grid_id": "uuid",    # reference to stored solution surface
  "solver_diagnostics": {
    "scheme": str, "courant_number": float, "max_error_estimate": float
  }
}
```

---

## 9. Success Metrics

| Metric | Target |
|--------|--------|
| Price error vs Black-Scholes analytic | < 0.01% |
| p99 API latency (1-D European) | < 100 ms |
| Test coverage | ≥ 90% |
| Security scan: critical CVEs | 0 |
| Audit log completeness | 100% of requests |

---

## 10. Milestones

| Phase | Deliverable | ETA |
|-------|-------------|-----|
| 0 | Repo scaffold, CI, linting | Week 1 |
| 1 | Core PDE solver (CN + FTCS + BTCS) + unit tests | Week 2-3 |
| 2 | BS → heat transform, European pricing, Greeks | Week 4 |
| 3 | American + Barrier options | Week 5-6 |
| 4 | Dupire local vol calibration | Week 7-8 |
| 5 | REST API + JWT auth + audit logging | Week 9-10 |
| 6 | Performance tuning, security audit, docs | Week 11-12 |

---

## 11. Open Questions

1. Should the 2-D solver (e.g. spread options) be in v1 scope?
2. Cloud provider preference for secrets manager?
3. On-prem DB or managed (RDS)?