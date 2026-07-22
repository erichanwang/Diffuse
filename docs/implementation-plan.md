# Diffuse implementation plan

This plan turns Diffuse into the Verified Numerical Pricing Workbench while preserving a green `main` branch. Tasks are ordered; each begins with the smallest failing test, ends with the full relevant gate, and is committed separately with the listed conventional commit message. History is preserved: merge or rebase normally and never force-push.

## Working agreement and gates

Run backend commands from the repository root:

```bash
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/mypy src
.venv/bin/pip-audit
```

Run frontend commands from `frontend/`:

```bash
npm ci
npm run build
npm run lint
npm audit --audit-level=high
```

Every task must leave its affected suite green. At each phase boundary, run all eight commands. Do not weaken assertions, exclude findings, or raise tolerances to make a gate pass.

The numerical acceptance limits are inclusive of grid, interpolation, and Greek discretization error:

- Price error: at most `max(0.25% relative, 0.001*K absolute)`.
- Delta absolute error: less than `0.002`.
- Gamma absolute error: less than `0.0002`.
- Theta absolute error: less than `0.05` per year.
- Vega and rho absolute error: less than `0.02` per percentage point.

## Phase 0: establish a green, secure baseline

### Task 0.1 - Pin the supported development baseline

Files:

- Modify `pyproject.toml` to set Python 3.12 as the checked type and lint target and to keep one authoritative dependency list.
- Modify `requirements.txt` and `requirements-dev.txt` only as needed to mirror the declared runtime and development dependencies.
- Modify existing Python files under `src/` and `tests/` only where Ruff or mypy reports a concrete baseline failure.
- Modify existing frontend files under `frontend/src/` only where the TypeScript build or ESLint reports a concrete baseline failure.
- Add `.github/workflows/ci.yml` with separate Python 3.12 and frontend jobs.

Test first:

1. Add CI steps that run the exact backend and frontend gate commands.
2. Run those commands locally and record existing failures before changing source.
3. Make only configuration, typing, lint, or compatibility changes needed for Python 3.12 and the existing frontend; do not suppress findings globally.

Acceptance:

- CI installs Python 3.12, creates `.venv`, installs the package with development dependencies, and runs pytest, Ruff, mypy, and `pip-audit`.
- CI runs `npm ci`, build, lint, and the high-severity npm audit from `frontend/`.
- Local pytest, Ruff, mypy, frontend build, and frontend lint commands succeed. Dependency-audit failures are fixed in Task 0.2 and remain visible in CI meanwhile.

Commit: `ci: establish Python 3.12 and frontend quality gates`

### Task 0.2 - Remove unused infrastructure and dependencies

Files:

- Modify `pyproject.toml`, `requirements.txt`, and `requirements-dev.txt`.
- Modify `src/diffuse/api/auth.py` and authentication tests only as required to replace an audited vulnerable JWT dependency without changing the RS256 contract.
- Modify `frontend/package.json` and `frontend/package-lock.json` only to select patched releases within the existing stack.
- Modify `src/diffuse/config.py` and `.env.example`.
- Modify `README.md` where setup or environment variables describe removed infrastructure.
- Remove an item under `docker/` only when repository-wide search and a deployment smoke check prove it has no supported use.

Test first:

1. Add `tests/unit/test_config.py` asserting that the supported settings load from a minimal environment and that documented security settings remain configurable.
2. Use repository-wide import and configuration searches to prove whether `structlog`, `aiosqlite`, `asyncpg`, `redis`, `DATABASE_URL`, and `REDIS_URL` are unused.
3. Remove only proven-unused packages and settings; retain FastAPI, authentication, metrics, HTTP clients, Click, NumPy, and test tooling that have executable callers.
4. Replace `python-jose` with `PyJWT[crypto]`, preserving explicit algorithm allowlisting and required-claim checks, because the installed `ecdsa` dependency is audit-blocking.
5. Update the existing Vite dependency and lockfile to the smallest patched release admitted by the current major version; do not change the frontend framework or build stack.

Acceptance:

- `rg -n "structlog|aiosqlite|asyncpg|redis|DATABASE_URL|REDIS_URL" src tests README.md .env.example pyproject.toml requirements.txt` returns no unsupported runtime references.
- `rg -n "python-jose|from jose|import jose" src tests pyproject.toml requirements*.txt` returns no matches.
- Both dependency audits and the complete backend suite pass.

Commit: `chore: remove unused runtime infrastructure`

### Task 0.3 - Lock security behavior into CI

Files:

- Modify `.github/workflows/ci.yml`.
- Modify `tests/integration/test_api_price.py` for shared authentication behavior or add `tests/integration/test_auth.py` if separation makes the cases clearer.
- Modify `src/diffuse/api/auth.py` only if a failing test exposes a real defect.

Test first:

1. Cover missing, malformed, expired, wrong-algorithm, and missing-`sub` tokens for REST.
2. Cover rejected WebSocket authentication without accepting a connection.
3. Assert that request bodies and bearer tokens do not appear in captured audit logs.

Contract:

- `_verify_token(token: str) -> dict[str, object]` accepts only the configured algorithm and requires `sub`.
- Authentication failures expose stable status/close codes without echoing token material.

Acceptance:

- Security tests pass with ephemeral test keys.
- `.venv/bin/pip-audit` and `npm audit --audit-level=high` run as blocking CI steps.

Commit: `test: enforce authentication and audit-log security`

## Phase 1: make the supported scope truthful

### Task 1.1 - Restrict public option contracts to European calls and puts

Files:

- Modify `src/diffuse/api/schemas.py`, `src/diffuse/api/routes/price.py`, `src/diffuse/api/routes/greeks.py`, `src/diffuse/api/routes/surface.py`, `src/diffuse/api/main.py`, and `src/diffuse/cli/main.py`.
- Modify `frontend/src/types.ts`, `frontend/src/components/ParamsForm.tsx`, and `frontend/src/components/HowItWorks.tsx`.
- Modify `tests/integration/test_api_price.py` and CLI tests added as `tests/integration/test_cli.py`.
- Remove American/barrier-only cases from `tests/unit/test_payoffs.py` and `tests/unit/test_schemes.py`.
- Remove now-unreachable American/barrier helpers from `src/diffuse/finance/payoffs.py`.

Test first:

1. Parameterize API, WebSocket, CLI, and surface tests for `european_call` and `european_put`.
2. Assert that `american_put`, `barrier_call`, and `barrier_put` fail request validation and are absent from CLI and form choices.
3. Assert that a put request cannot receive call payoff or call Greeks.

Contract:

- `OptionType = Literal["european_call", "european_put"]` is the only public option-type contract.
- All public transports reject unsupported types before numerical work begins.

Acceptance:

- OpenAPI, CLI help, frontend controls, and response tests expose only the two supported contracts.
- No American or barrier branch remains reachable from a public entry point.

Commit: `fix: restrict pricing to validated European options`

### Task 1.2 - Remove unsupported trading and arbitrage claims

Files:

- Modify `README.md`, `src/diffuse/__init__.py`, `src/diffuse/markets/__init__.py`, `src/diffuse/cli/main.py`, and user-facing frontend copy under `frontend/src/`.
- Remove `src/diffuse/markets/arb.py`.
- Remove `find_mispriced_markets` from `src/diffuse/markets/manifold.py` and `src/diffuse/markets/polymarket.py`.
- Modify `tests/integration/test_manifold.py` and `tests/integration/test_polymarket.py` to remove claim-oriented cases while preserving deterministic client parsing tests.

Test first:

1. Add CLI help tests proving that no `arb`, `mispriced`, `opportunity`, or trade-recommendation command is exposed.
2. Keep mocked market-client tests for fetch and normalized time-series behavior.
3. Search all human-facing copy for claims of fair value, executable profit, or trading signals.

Acceptance:

- `rg -ni "arbitrage|mispric|trading signal|fair value|profit opportunity" README.md src frontend/src` returns only explicit methodological disclaimers, if any.
- No output ranks markets as trades or labels historical model output as an edge.

Commit: `fix: remove unsupported market opportunity claims`

## Phase 2: build one verified numerical pricing path

### Task 2.1 - Add the analytic Black-Scholes reference

Files:

- Add `src/diffuse/finance/black_scholes.py`.
- Add `tests/unit/test_black_scholes.py`.

Test first:

1. Add published-value cases for calls and puts, put-call parity, zero dividend, nonzero dividend, negative supported rates, and near-expiry inputs.
2. Add finite-difference checks against the analytic Greeks using scale-aware bumps.
3. Add invalid-input cases for nonpositive spot, strike, volatility, or maturity.

Contracts:

```python
def black_scholes_price(
    option_type: Literal["european_call", "european_put"],
    S0: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
) -> float: ...

def black_scholes_greeks(
    option_type: Literal["european_call", "european_put"],
    S0: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
) -> dict[str, float]: ...
```

Use `math.erf` for the normal CDF. Return theta per year and vega/rho per one percentage-point change.

Acceptance:

- Reference cases and parity pass to `1e-10` where inputs are not near a singular limit.
- The reference module imports only the Python standard library.

Commit: `feat: add analytic Black-Scholes reference`

### Task 2.2 - Correct transformed far-field and implicit boundaries

Files:

- Modify `src/diffuse/solver/boundary.py`, `src/diffuse/solver/schemes.py`, `src/diffuse/solver/solver.py`, `src/diffuse/finance/transform.py`, and `src/diffuse/finance/payoffs.py`.
- Modify `tests/unit/test_transform.py`, `tests/unit/test_schemes.py`, and `tests/unit/test_payoffs.py`.

Test first:

1. At several `tau` values, transform the original-space call limits `0` and `S*exp(-q*remaining)-K*exp(-r*remaining)` and put limits `K*exp(-r*remaining)-S*exp(-q*remaining)` and `0`; assert the boundary provider returns those transformed values.
2. Construct a one-step BTCS system and assert the new-time boundary terms affect its right-hand side before the solve.
3. Construct a one-step CN system and assert both old-time and new-time boundary contributions are included.
4. Retain FTCS stability rejection for Courant number above `0.5`.

Contracts:

```python
class BlackScholesBoundary:
    def values(self, tau: float) -> tuple[float, float]: ...

def btcs_step(
    u: np.ndarray, r: float, boundary_new: tuple[float, float]
) -> np.ndarray: ...

def cn_step(
    u: np.ndarray,
    r: float,
    boundary_old: tuple[float, float],
    boundary_new: tuple[float, float],
) -> np.ndarray: ...
```

`HeatSolver.solve` must obtain boundary values before each implicit step. It must not solve with stale values and overwrite the result afterward.

Acceptance:

- Boundary unit tests fail against the current zero-gradient and post-solve behavior and pass after the change.
- European price convergence improves as `N_x` and `N_t` increase for representative call and put cases.

Commit: `fix: apply transformed boundaries inside implicit solves`

### Task 2.3 - Introduce the shared typed pricing service

Files:

- Add `src/diffuse/finance/pricing.py`.
- Modify `src/diffuse/api/schemas.py`, `src/diffuse/api/routes/price.py`, `src/diffuse/api/routes/greeks.py`, `src/diffuse/api/routes/surface.py`, `src/diffuse/api/main.py`, `src/diffuse/cli/main.py`, and `src/diffuse/finance/greeks.py`.
- Add `tests/unit/test_pricing.py` and modify API/CLI tests.

Test first:

1. For the same typed input, compare service, REST, WebSocket, CLI JSON, and surface-point outputs exactly after documented rounding.
2. Cover both option types and all retained schemes.
3. Monkeypatch the shared service in transport tests and assert each entry point calls it once rather than reconstructing a grid.

Contracts:

```python
@dataclass(frozen=True)
class PricingInput:
    option_type: Literal["european_call", "european_put"]
    S0: float
    K: float
    r: float
    q: float
    sigma: float
    T: float
    scheme: Literal["cn", "ftcs", "btcs"] = "cn"
    N_x: int = 500
    N_t: int = 500

@dataclass(frozen=True)
class PricingResult:
    price: float
    greeks: dict[str, float]
    scheme: str
    courant_number: float

def price_option(request: PricingInput) -> PricingResult: ...
```

Pydantic request models validate transport data and convert to `PricingInput`. The service owns payoff selection, transformed boundaries, solving, interpolation, and contract-specific Greeks. API and CLI layers own only authentication, parsing, scheduling, rounding, and serialization.

Acceptance:

- No grid construction or payoff selection remains in API, WebSocket, CLI, surface, or Greek route modules.
- `rg -n "HeatSolver|UniformGrid|european_(call|put)_ic" src/diffuse/api src/diffuse/cli` returns no matches.

Commit: `refactor: route pricing through one typed service`

### Task 2.4 - Validate prices and Greeks over the parameter matrix

Files:

- Add `tests/validation/test_black_scholes_matrix.py`.
- Modify `src/diffuse/finance/greeks.py` and `src/diffuse/finance/pricing.py` only for failures demonstrated by the matrix.

Test first:

1. Build deterministic call/put cases spanning `S0/K` values `0.5`, `0.8`, `1.0`, `1.2`, `1.5`; maturities `0.05`, `0.25`, `1.0`, `5.0`; volatilities `0.10`, `0.20`, `0.60`; rates `-0.01`, `0.00`, `0.05`, `0.15`; and dividends `0.00`, `0.03`, `0.10`.
2. Use a documented pairwise matrix that covers every listed level without an unnecessarily large Cartesian product.
3. Compare numerical prices and every Greek to `black_scholes.py`.
4. Add sign and parity invariants: call delta in `[0, 1]`, put delta in `[-1, 0]`, gamma nonnegative, and call-put parity within the price tolerance.

Units:

- Delta is price change per one spot unit.
- Gamma is delta change per one spot unit.
- Theta is price change per year of calendar time.
- Vega and rho are price changes per one percentage-point change in volatility or rate.

Acceptance:

- Every matrix case satisfies the exact price and Greek limits listed in this plan.
- Failure messages print option type, inputs, grid, observed value, reference value, and allowed error.

Commit: `test: validate numerical prices and Greeks`

## Phase 3: measure and improve performance

### Task 3.1 - Add reproducible standard-library benchmarks

Files:

- Add `benchmarks/benchmark_pricing.py`.
- Add `tests/unit/test_benchmark_contract.py` to exercise benchmark argument parsing and JSON schema without asserting speed.

Test first:

1. Assert benchmark JSON includes Python version, platform, warmups, repetitions, case inputs, median latency, and peak RSS.
2. Assert invalid warmup, repetition, or grid values fail with a nonzero exit.

Contract:

```python
def benchmark_case(
    request: PricingInput, warmups: int, repetitions: int
) -> dict[str, object]: ...
```

Use `argparse`, `time.perf_counter_ns`, `statistics.median`, and `resource.getrusage`. Run each case in a fresh subprocess when comparing peak RSS so previous allocations do not contaminate results. Include `501 x 501`, `2001 x 2001`, and `5001 x 5001` grids for call and put pricing.

Acceptance:

```bash
.venv/bin/python benchmarks/benchmark_pricing.py --warmups 2 --repetitions 7 --output benchmark-baseline.json
```

- Repeated runs produce the same schema and cover all declared cases.
- Benchmark code has no third-party benchmarking dependency.

Commit: `test: add reproducible pricing benchmarks`

### Task 3.2 - Eliminate unnecessary full-history allocation

Files:

- Modify `src/diffuse/solver/solver.py`, `src/diffuse/finance/greeks.py`, and `src/diffuse/finance/pricing.py`.
- Modify `tests/unit/test_schemes.py`, `tests/unit/test_greeks.py`, and `tests/unit/test_pricing.py`.

Test first:

1. Assert terminal-only pricing retains no array of shape `(N_t + 1, N_x)`.
2. Assert Greek calculation retains only the terminal and immediately previous slices required for theta.
3. Compare terminal prices and Greeks from rolling storage with the existing full-history results within `1e-12` before deleting the old path.

Contract:

```python
@dataclass(frozen=True)
class SolveResult:
    terminal: np.ndarray
    previous: np.ndarray | None

def solve(
    self, u_initial: np.ndarray, *, retain_previous: bool = False
) -> SolveResult: ...
```

Acceptance:

- The `5001 x 5001` benchmark no longer allocates the roughly 200 MB history array.
- Keep the change only if the benchmark shows at least 30% lower peak RSS with no numerical tolerance regression.

Commit: `perf: retain only required solver time slices`

### Task 3.3 - Keep CPU pricing off the event loop

Files:

- Modify `src/diffuse/api/routes/price.py`, `src/diffuse/api/routes/greeks.py`, `src/diffuse/api/routes/surface.py`, and `src/diffuse/api/main.py`.
- Add `tests/integration/test_api_concurrency.py`.

Test first:

1. Replace the shared pricing service with a blocking sentinel and assert an unrelated health request completes while pricing is running.
2. Assert REST, WebSocket, Greeks, and surface paths all schedule CPU work consistently.
3. Assert numerical exceptions still return the documented client error rather than disappearing in a worker thread.

Contract:

- Async handlers call the synchronous shared pricing service through `asyncio.to_thread`.
- Surface work returns explicit failed points with stable error detail; it never catches every exception and silently emits `null`.

Acceptance:

- The concurrency test proves `/health` remains responsive during a blocked pricing call.
- Surface tests distinguish successful points, validation failures, and solver failures.

Commit: `fix: move CPU pricing off the event loop`

### Task 3.4 - Apply only measured follow-up optimizations

Files:

- Modify only profiler-identified hot paths under `src/diffuse/`.
- Add focused regression coverage beside the affected module.
- Add `docs/performance.md` in Phase 6, not during exploratory measurement.

Process:

1. Capture a baseline with Task 3.1.
2. Make one isolated change.
3. Run identical benchmark cases at least seven times before and after.
4. Revert the change unless it lowers median latency by at least 20% or peak RSS by at least 30%, without breaching numerical tolerances.

Acceptance:

- The commit includes the benchmark JSON paths and summary in its message body.
- No cache, parallel solver, compiled extension, alternate array library, or new service is added without qualifying evidence.

Commit: `perf: optimize measured pricing bottleneck`

## Phase 4: replace invalid market claims with diagnostics

### Task 4.1 - Implement irregular-time logit diagnostics once

Files:

- Add `src/diffuse/markets/diagnostics.py`.
- Add `tests/unit/test_market_diagnostics.py`.
- Modify `src/diffuse/markets/manifold.py` and `src/diffuse/markets/polymarket.py` to call the shared function.

Test first:

1. Recover known drift and volatility from a deterministic irregular-time logit series within stated statistical tolerance.
2. Cover duplicate timestamps, unsorted observations, probabilities at `0` and `1`, fewer than two valid increments, and nonfinite values.
3. Prove estimates are invariant when timestamps are converted consistently between seconds and days.
4. Assert constant logit probability returns zero drift and zero volatility.

Contracts:

```python
@dataclass(frozen=True)
class ProbabilityObservation:
    timestamp_seconds: float
    probability: float

@dataclass(frozen=True)
class LogitDiagnostics:
    drift_per_day: float
    volatility_per_sqrt_day: float
    observations: int
    elapsed_days: float
    start_timestamp: float
    end_timestamp: float

def fit_logit_diagnostics(
    observations: Sequence[ProbabilityObservation],
) -> LogitDiagnostics: ...
```

For valid increments, estimate drift from total logit change divided by total elapsed days. Estimate diffusion volatility from `(dx - drift*dt) / sqrt(dt)` values themselves; do not use the summary `residuals` array returned by `numpy.linalg.lstsq`. Never project from the last observation with `dt=0`.

Acceptance:

- Both venue clients return identical diagnostics for identical normalized observations.
- Output fields document `per_day` and `per_sqrt_day`; no raw-second unit is exposed.

Commit: `fix: add irregular-time logit diagnostics`

### Task 4.2 - Expose diagnostics without financial conclusions

Files:

- Modify `src/diffuse/cli/main.py`, `README.md`, and relevant market-client docstrings.
- Add or modify `tests/integration/test_cli.py`, `tests/integration/test_manifold.py`, and `tests/integration/test_polymarket.py`.

Test first:

1. Assert `diffuse markets diagnose` reports venue, market identifier, observation window, count, drift per day, and volatility per square-root day.
2. Assert insufficient or malformed histories produce an explicit diagnostic error.
3. Assert output does not contain rankings, edges, target probabilities, expected returns, transaction economics, or execution language.

Acceptance:

- CLI and README describe the result as a historical diagnostic only.
- Automated contract matching and cross-venue execution economics remain absent.

Commit: `feat: expose historical market diagnostics`

## Phase 5: deliver the professional numerical workbench

### Task 5.1 - Align interface language and flow with verified pricing

Files:

- Modify `frontend/src/App.tsx`, `frontend/src/index.css`, `frontend/src/types.ts`, `frontend/src/components/ParamsForm.tsx`, `frontend/src/components/PriceDisplay.tsx`, `frontend/src/components/GreeksPanel.tsx`, `frontend/src/components/TradeChart.tsx`, and `frontend/src/components/HowItWorks.tsx`.
- Rename or remove `TradeChart.tsx` if its concept remains transaction-oriented.

Test first:

1. Add the smallest existing-stack frontend test setup only if one is already available; otherwise use TypeScript build, lint, and a documented manual interaction checklist rather than adding a framework.
2. Verify keyboard order, visible labels, error association, loading state, and color-independent status cues.
3. Verify the option selector contains only European call and put.

Product behavior:

- Present inputs, numerical price, analytic reference, absolute/relative error, Greeks with units, scheme, grid, and Courant number in one clear flow.
- Replace trade/history language with calculation/run history.
- Keep advanced grid and scheme controls secondary but visible.
- Preserve the existing React, Vite, Tailwind, Recharts, and Plotly stack.

Acceptance:

- `npm run build` and `npm run lint` pass.
- At desktop and narrow widths, the primary pricing flow has no horizontal overflow and all controls are keyboard reachable.

Commit: `feat: present a verified numerical pricing workbench`

### Task 5.2 - Make surfaces and failures auditable

Files:

- Modify `frontend/src/components/SurfacePlot3D.tsx`, `frontend/src/App.tsx`, `frontend/src/types.ts`, `src/diffuse/api/schemas.py`, and `src/diffuse/api/routes/surface.py`.
- Modify surface API tests in `tests/integration/test_api_price.py` or add `tests/integration/test_api_surface.py`.

Test first:

1. Assert each surface point is either a value with its grid metadata or an error with a stable code and message.
2. Assert partial failures produce a visible summary and identifiable cells instead of disappearing.
3. Assert a complete failure is not rendered as an empty valid surface.

Contract:

```python
class SurfacePoint(BaseModel):
    strike: float
    maturity: float
    price: float | None
    error_code: str | None = None
    error_message: str | None = None
```

Exactly one of `price` and `error_code` is populated. Error messages contain no secrets or stack traces.

Acceptance:

- Mocked solver failures remain visible from service through REST response to rendered interface.
- Surface call and put values meet the Phase 2 price threshold at sampled points.

Commit: `fix: expose surface calculation failures`

## Phase 6: publish reproducible evidence

### Task 6.1 - Publish methodology and validation evidence

Files:

- Add `docs/methodology.md` and `docs/validation.md`.
- Modify `README.md` to link the evidence and state the supported scope.

Content requirements:

- `docs/methodology.md` defines the Black-Scholes assumptions, heat transform, payoff, far-field boundaries, CN/BTCS/FTCS behavior, interpolation, Greek units, and known limits.
- `docs/validation.md` records the analytic reference, parameter matrix, exact tolerances, command, Python version, dependency lock state, and latest result date.
- Both documents state that American options and barriers require independent reference validation before exposure.

Acceptance:

- Every displayed equation maps to a tested function or named source file.
- The validation command is `.venv/bin/pytest -q tests/validation/test_black_scholes_matrix.py` and passes from a clean checkout.

Commit: `docs: publish pricing methodology and validation`

### Task 6.2 - Publish performance evidence

Files:

- Add `docs/performance.md`.
- Store the accepted baseline and current benchmark JSON under `benchmarks/results/` with environment-identifying filenames.

Content requirements:

- Report hardware, operating system, Python and NumPy versions, warmups, repetitions, cases, median latency, peak RSS, and command.
- Show before/after values for each retained optimization and the percentage change.
- State that results are local measurements, not universal throughput guarantees.

Acceptance:

```bash
.venv/bin/python benchmarks/benchmark_pricing.py --warmups 2 --repetitions 7 --output benchmarks/results/current.json
```

- Every optimization named in the document meets the 20% median-latency or 30% peak-RSS gate.

Commit: `docs: publish reproducible performance evidence`

### Task 6.3 - Test and document production deployment

Files:

- Modify `docker/Dockerfile.prod`, `docker/nginx.conf`, `docker/supervisord.conf`, and `docker/docker-compose.yml` only where the smoke test demonstrates a deployment defect.
- Add `scripts/smoke_deployment.py` using the Python standard library.
- Add `docs/deployment.md` and modify `README.md`.

Test first:

1. The smoke script waits with a bounded timeout for `/health`, validates the version response, authenticates, prices one call and one put, compares them with the analytic reference using the Phase 2 price threshold, and exits nonzero on any failure.
2. Verify the frontend production asset is served and unknown API routes do not return the application shell.
3. Verify container logs do not contain credentials or bearer tokens.

Acceptance:

```bash
docker compose -f docker/docker-compose.yml build --no-cache
docker compose -f docker/docker-compose.yml up -d
.venv/bin/python scripts/smoke_deployment.py --base-url http://localhost
docker compose -f docker/docker-compose.yml down
```

- Record image identifiers, command output, date, and environment in `docs/deployment.md`.
- Run all eight backend/frontend gate commands once more before release.

Commit: `docs: verify and document production deployment`

## Scope guardrails

Do not expose American or barrier contracts until an independent implementation or published dataset validates prices, exercise behavior, and Greeks across a contract-specific matrix. Do not add automated contract matching until venue identifiers, resolution rules, settlement assets, fees, depth, latency, and executable sizing are tested end to end.

Do not add Rust, C++, GPU paths, Kubernetes, microservices, or a new frontend framework. Reconsider one only after the standard implementation is correct and reproducible measurements show that the existing architecture cannot meet a stated product requirement.
