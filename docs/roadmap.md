# Diffuse: Verified Numerical Pricing Workbench

Diffuse will become a focused, evidence-backed workbench for understanding finite-difference option pricing. The product will expose only capabilities that are independently validated, make numerical error visible, and publish reproducible performance and deployment evidence.

## Product principles

- Correctness before breadth: support European calls and puts until additional contracts have independent reference validation.
- One pricing path: REST, WebSocket, CLI, surfaces, and the web interface must report the same result for the same input.
- Measured performance: retain an optimization only when benchmarks show at least 20% lower median latency or 30% lower peak RSS.
- Honest interpretation: prediction-market outputs are historical drift and volatility diagnostics, not fair values, trades, mispricing, or arbitrage.
- Reproducible evidence: methodology, tolerances, benchmarks, security checks, and deployment verification ship with the product.

## Starting point

The current implementation has material correctness and scope risks:

- American exercise is applied as a post-hoc projection, and its transformed obstacle omits `exp(-beta*tau)`.
- Barrier requests have no level or direction, and `barrier_put` uses a call payoff.
- Every option type receives European-call Greeks.
- Zero-gradient boundaries are not transformed Black-Scholes far-field boundaries; CN and BTCS overwrite boundary values after the implicit solve.
- Pricing is duplicated across REST, WebSocket, CLI, surface, and Greek calculations.
- Prediction-market projection uses `dt=0`; `numpy.linalg.lstsq` residual output is misused; raw-second units are undocumented.
- No executable contract matching or transaction-cost model supports cross-venue arbitrage claims.
- Surface calculation silently converts failures to missing values, synchronous CPU work in REST handlers blocks the event loop, and a `5001 x 5001` history can consume about 200 MB before Greeks.

## Phases

### 0. Green baseline

Establish Python 3.12 and frontend quality gates, dependency security checks, and repeatable CI. Remove only repository-proven unused database, cache, and third-party logging dependencies and their related configuration so the supported system is explicit.

### 1. Truthful scope

Expose only validated European calls and puts. Remove American and barrier controls, unsupported tests, and all trading, mispricing, and arbitrage claims from the API, CLI, interface, and documentation. American and barrier pricing remain out of scope until independent reference validation exists.

### 2. Verified numerical core

Add a standard analytic Black-Scholes reference and route every interface through one typed pricing service. Correct transformed far-field boundaries, incorporate implicit boundary values into CN and BTCS systems, calculate contract-specific Greeks with documented units, and validate a representative parameter matrix against explicit tolerances.

### 3. Evidence-led performance

Publish standard-library latency and peak-memory benchmarks. Replace full-history allocation where the caller needs only terminal or adjacent time slices, move CPU-bound API work off the event loop, and retain further optimizations only when they meet the measured improvement gate.

### 4. Honest market diagnostics

Replace invalid prediction-market projection with irregular-time logit drift and volatility estimation. Report sample window, observation count, elapsed-time units, and diagnostics without turning historical estimates into fair-value, mispricing, trading, or arbitrage conclusions.

### 5. Professional workbench

Refine the existing React interface into a quiet numerical workbench: focused inputs, numerical method context, reference comparison, convergence and surface views, explicit failures, accessible states, and exportable results. Reuse the current frontend stack.

### 6. Published evidence

Ship concise methodology, validation, performance, security, and deployment records. A release is complete only when the documented commands pass on Python 3.12, the production frontend builds, dependency audits have no high-severity findings, and the deployment smoke test is recorded.

## Deliberate exclusions

American options, barriers, and automated contract matching are excluded until independent reference data and contract-level tests exist. Rust, C++, GPU acceleration, Kubernetes, microservices, and new frontend frameworks are excluded unless later measurements demonstrate a need.
