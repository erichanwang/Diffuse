import { useState } from "react";

// ---------------------------------------------------------------------------
// Section data
// ---------------------------------------------------------------------------

interface AlgorithmSection {
  id: string;
  title: string;
  subtitle: string;
  icon: string;
  content: React.ReactNode;
}

function MathFormula({ formula }: { formula: string }) {
  return (
    <code className="block bg-terminal-bg border border-terminal-border rounded px-3 py-2 my-2 text-[11px] font-mono text-trade-green leading-relaxed overflow-x-auto">
      {formula}
    </code>
  );
}

const SECTIONS: AlgorithmSection[] = [
  {
    id: "overview",
    title: "Quantitative Finance Engine",
    subtitle: "Heat-equation PDE option pricing & prediction market analysis",
    icon: "∑",
    content: (
      <div className="space-y-3 text-[11px] leading-relaxed">
        <p>
          <strong className="text-terminal-bright">Diffuse</strong> is a
          quantitative finance engine that prices financial derivatives by
          solving the <strong className="text-terminal-bright">heat equation</strong>{" "}
          — the same PDE that describes diffusion of particles in physics.
        </p>
        <p>
          The core insight: the{" "}
          <strong className="text-trade-green">Black-Scholes PDE</strong> from
          option pricing theory can be transformed into the dimensionless heat
          equation via a change of variables. This lets us use well-understood
          numerical methods from computational physics to price options with
          high accuracy.
        </p>
        <div className="grid grid-cols-2 gap-3 mt-3">
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-[9px] uppercase tracking-wider text-terminal-muted mb-1">Supported Options</div>
            <ul className="space-y-0.5 text-terminal-text">
              <li>• European calls &amp; puts</li>
              <li>• American puts (early exercise)</li>
              <li>• Barrier (knock-out) options</li>
            </ul>
          </div>
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-[9px] uppercase tracking-wider text-terminal-muted mb-1">Key Features</div>
            <ul className="space-y-0.5 text-terminal-text">
              <li>• Full Greeks (Δ, Γ, Θ, V, Ρ)</li>
              <li>• 3D price surface plots</li>
              <li>• Real-time WebSocket streaming</li>
            </ul>
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "bs-heat",
    title: "Black-Scholes → Heat Equation",
    subtitle: "The math that connects finance to physics",
    icon: "∂",
    content: (
      <div className="space-y-3 text-[11px] leading-relaxed">
        <p>
          The <strong className="text-trade-green">Black-Scholes PDE</strong> for
          option price V(S,t) is:
        </p>
        <MathFormula formula="∂V/∂t + (r-q)S·∂V/∂S + ½σ²S²·∂²V/∂S² − rV = 0" />
        <p>
          Through a clever change of variables (x = ln(S/K), τ = σ²(T-t)/2), this
          reduces to the <strong className="text-terminal-bright">1-D heat equation</strong>:
        </p>
        <MathFormula formula="∂u/∂τ = ∂²u/∂x²" />
        <p>
          With the inverse transform to recover option prices:
        </p>
        <MathFormula formula="V(S,t) = K · exp(α·x + β·τ) · u(x,τ)" />
        <p className="text-terminal-muted text-[10px]">
          where α = ½ − (r−q)/σ² and β = −(α² + 2r/σ²). This transformation
          maps the financial problem onto a well-studied physical system.
        </p>
        <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2 mt-2">
          <div className="text-[9px] uppercase tracking-wider text-terminal-muted mb-1">Pipeline</div>
          <code className="text-[10px] text-terminal-bright font-mono">
            BS params → heat transform → initial condition → PDE solve → inverse transform → price
          </code>
        </div>
      </div>
    ),
  },
  {
    id: "schemes",
    title: "Numerical Schemes",
    subtitle: "FTCS, BTCS & Crank-Nicolson finite-difference methods",
    icon: "Δ",
    content: (
      <div className="space-y-3 text-[11px] leading-relaxed">
        <p>
          The heat equation is solved numerically on a discrete grid using
          finite-difference approximations. Three schemes are available:
        </p>

        <div className="border border-terminal-border rounded overflow-hidden">
          <table className="w-full text-[10px] font-mono">
            <thead>
              <tr className="bg-terminal-surface border-b border-terminal-border text-terminal-muted">
                <th className="text-left p-2 font-medium">Scheme</th>
                <th className="text-left p-2 font-medium">Type</th>
                <th className="text-left p-2 font-medium">Stability</th>
                <th className="text-left p-2 font-medium">Accuracy</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-terminal-border/50">
                <td className="p-2 text-trade-green font-semibold">Crank-Nicolson</td>
                <td className="p-2 text-terminal-text">Implicit (θ=½)</td>
                <td className="p-2 text-trade-green">Unconditional</td>
                <td className="p-2 text-terminal-bright">O(Δt², Δx²)</td>
              </tr>
              <tr className="border-b border-terminal-border/50">
                <td className="p-2 text-trade-amber font-semibold">BTCS</td>
                <td className="p-2 text-terminal-text">Implicit</td>
                <td className="p-2 text-trade-green">Unconditional</td>
                <td className="p-2 text-terminal-bright">O(Δt, Δx²)</td>
              </tr>
              <tr>
                <td className="p-2 text-trade-red font-semibold">FTCS</td>
                <td className="p-2 text-terminal-text">Explicit</td>
                <td className="p-2 text-trade-red">Conditional (r ≤ ½)</td>
                <td className="p-2 text-terminal-bright">O(Δt, Δx²)</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="mt-2 space-y-2">
          <div>
            <div className="text-[10px] font-semibold text-trade-green mb-1">
              Crank-Nicolson (Default) ⭐
            </div>
            <p className="text-[10px] text-terminal-text">
              Second-order accurate in both time and space. Unconditionally
              stable. Uses the Thomas algorithm to solve a tridiagonal system
              at each step. The recommended scheme for most use cases.
            </p>
          </div>
          <div>
            <div className="text-[10px] font-semibold text-trade-amber mb-1">BTCS</div>
            <p className="text-[10px] text-terminal-text">
              Fully implicit backward Euler. First-order in time but
              unconditionally stable. More diffusive than Crank-Nicolson.
            </p>
          </div>
          <div>
            <div className="text-[10px] font-semibold text-trade-red mb-1">FTCS</div>
            <p className="text-[10px] text-terminal-text">
              The simplest explicit scheme. Computationally cheap per step
              but requires r = Δt/Δx² ≤ 0.5 for stability. Useful for
              educational purposes.
            </p>
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "greeks",
    title: "Greeks Computation",
    subtitle: "Risk sensitivities via finite differences & bump-and-revalue",
    icon: "Γ",
    content: (
      <div className="space-y-3 text-[11px] leading-relaxed">
        <p>
          All five standard Greeks are computed from the PDE solution grid:
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-trade-green text-[10px] font-semibold mb-0.5">Δ Delta</div>
            <code className="text-[9px] font-mono">dC/dS</code>
            <p className="text-[9px] text-terminal-muted mt-0.5">
              Central difference on the solution grid with 2% S-perturbation
            </p>
          </div>
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-trade-amber text-[10px] font-semibold mb-0.5">Γ Gamma</div>
            <code className="text-[9px] font-mono">d²C/dS²</code>
            <p className="text-[9px] text-terminal-muted mt-0.5">
              Second-order central difference with 5% S-perturbation
            </p>
          </div>
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-trade-red text-[10px] font-semibold mb-0.5">Θ Theta</div>
            <code className="text-[9px] font-mono">dC/dt</code>
            <p className="text-[9px] text-terminal-muted mt-0.5">
              Backward difference in tau-space converted to calendar time
            </p>
          </div>
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-terminal-bright text-[10px] font-semibold mb-0.5">V Vega</div>
            <code className="text-[9px] font-mono">dC/dσ</code>
            <p className="text-[9px] text-terminal-muted mt-0.5">
              Bump σ by 1%, re-solve PDE, central difference
            </p>
          </div>
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2 col-span-1 sm:col-span-2 sm:w-1/2">
            <div className="text-terminal-bright text-[10px] font-semibold mb-0.5">Ρ Rho</div>
            <code className="text-[9px] font-mono">dC/dr</code>
            <p className="text-[9px] text-terminal-muted mt-0.5">
              Bump r by 0.01%, re-solve PDE, central difference
            </p>
          </div>
        </div>
      </div>
    ),
  },
  {
    id: "markets",
    title: "Prediction Markets & Arbitrage",
    subtitle: "Diffusion models for Manifold & Polymarket",
    icon: "📊",
    content: (
      <div className="space-y-3 text-[11px] leading-relaxed">
        <p>
          The engine extends beyond derivatives to{" "}
          <strong className="text-terminal-bright">prediction market analysis</strong>.
          Supported platforms:
        </p>
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-[10px] font-semibold text-trade-green mb-1">Manifold Markets</div>
            <p className="text-[9px] text-terminal-muted">
              Free public REST API at api.manifold.markets/v0.
              Fetch markets, bets, probability history, and search.
            </p>
          </div>
          <div className="bg-terminal-surface/50 border border-terminal-border rounded p-2">
            <div className="text-[10px] font-semibold text-trade-amber mb-1">Polymarket</div>
            <p className="text-[9px] text-terminal-muted">
              CLOB + Gamma APIs at clob.polymarket.com.
              Order books, midpoint pricing, and historical candles.
            </p>
          </div>
        </div>
        <div>
          <div className="text-[10px] font-semibold text-terminal-bright mb-1">Diffusion Model Arbitrage</div>
          <p className="text-[10px] text-terminal-text">
            For each market, the engine converts the probability time series to
            log-odds space, then fits a simple diffusion process:
          </p>
          <MathFormula formula="dx = μ·dt + σ·dW,  where x = ln(p/(1-p))" />
          <p className="text-[10px] text-terminal-text">
            Markets where the current probability diverges significantly from
            the model-implied fair value are flagged as potential arbitrage
            opportunities — a quantitative edge in prediction markets.
          </p>
        </div>
      </div>
    ),
  },
  {
    id: "architecture",
    title: "System Architecture",
    subtitle: "Solver → API → WebSocket → React frontend",
    icon: "⚙",
    content: (
      <div className="space-y-3 text-[11px] leading-relaxed">
        <div className="bg-terminal-surface/50 border border-terminal-border rounded p-3">
          <pre className="text-[10px] font-mono text-terminal-text leading-relaxed">
{`src/diffuse/
├── solver/       # PDE grid, FTCS/BTCS/CN schemes, solver
├── finance/      # BS→heat transform, payoffs, Greeks
├── markets/      # Manifold & Polymarket API clients
├── api/          # FastAPI (routes, auth, WebSocket)
├── cli/          # Click CLI
└── config.py     # Environment config

frontend/
├── components/   # React trader dashboard
└── hooks/        # WebSocket with auto-reconnect`}
          </pre>
        </div>
        <p className="text-[10px] text-terminal-muted">
          The Python backend exposes REST and WebSocket endpoints. The React
          frontend provides a terminal-styled trader UI with real-time pricing,
          3D surface plots, and trade history visualization.
        </p>
      </div>
    ),
  },
];

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function HowItWorks() {
  const [openSection, setOpenSection] = useState<string | null>("overview");

  const toggleSection = (id: string) => {
    setOpenSection((prev) => (prev === id ? null : id));
  };

  return (
    <div className="border border-terminal-border rounded bg-terminal-surface/30 overflow-hidden">
      {/* Header */}
      <div className="border-b border-terminal-border px-3 py-2 flex items-center gap-2 bg-terminal-surface/50">
        <span className="text-trade-green text-[10px] font-bold font-mono">❯</span>
        <h2 className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
          How It Works — Quantitative Finance Engine
        </h2>
        <span className="ml-auto text-[9px] text-terminal-muted font-mono">
          {SECTIONS.length} modules
        </span>
      </div>

      {/* Sections */}
      <div className="divide-y divide-terminal-border">
        {SECTIONS.map((section) => {
          const isOpen = openSection === section.id;
          return (
            <div key={section.id}>
              {/* Section header (clickable) */}
              <button
                onClick={() => toggleSection(section.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-terminal-surface/50 ${
                  isOpen ? "bg-terminal-surface/30" : ""
                }`}
              >
                <span className="w-6 h-6 flex items-center justify-center text-[11px] font-mono bg-terminal-surface border border-terminal-border rounded shrink-0">
                  {section.icon}
                </span>
                <div className="flex-1 min-w-0">
                  <div className="text-[11px] font-medium text-terminal-bright truncate">
                    {section.title}
                  </div>
                  <div className="text-[9px] text-terminal-muted truncate">
                    {section.subtitle}
                  </div>
                </div>
                <svg
                  className={`w-3 h-3 text-terminal-muted transition-transform shrink-0 ${
                    isOpen ? "rotate-180" : ""
                  }`}
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path d="M6 9l6 6 6-6" />
                </svg>
              </button>

              {/* Section content (collapsible) */}
              <div
                className={`overflow-hidden transition-all duration-200 ${
                  isOpen ? "max-h-[2000px] opacity-100" : "max-h-0 opacity-0"
                }`}
              >
                <div className="px-3 pb-3 pt-1">
                  <div className="pl-9">
                    {section.content}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
