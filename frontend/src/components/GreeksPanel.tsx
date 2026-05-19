import type { Greeks } from "../types";

interface GreeksPanelProps {
  greeks: Greeks | null;
}

const GREEK_META: { key: keyof Greeks; label: string; symbol: string; color: string; format: (v: number) => string }[] = [
  { key: "delta", label: "Delta", symbol: "Δ", color: "text-trade-green", format: (v) => v.toFixed(4) },
  { key: "gamma", label: "Gamma", symbol: "Γ", color: "text-trade-amber", format: (v) => v.toFixed(6) },
  { key: "theta", label: "Theta", symbol: "Θ", color: "text-trade-red", format: (v) => v.toFixed(4) },
  { key: "vega", label: "Vega", symbol: "V", color: "text-terminal-bright", format: (v) => v.toFixed(4) },
  { key: "rho", label: "Rho", symbol: "Ρ", color: "text-cyan-400", format: (v) => v.toFixed(4) },
];

function formatGreek(value: number): string {
  if (Math.abs(value) < 1e-10) return "0.0000";
  if (Math.abs(value) < 0.01) return value.toFixed(6);
  if (Math.abs(value) < 1) return value.toFixed(4);
  const formatted = value.toFixed(4);
  return formatted === "-0.0000" ? "0.0000" : formatted;
}

function GreekBar({ value, absMax }: { value: number; absMax: number }) {
  const pct = absMax > 0 ? Math.min(Math.abs(value) / absMax, 1) : 0;
  const isPos = value >= 0;
  return (
    <div className="w-full h-1 bg-terminal-border rounded-full mt-1 overflow-hidden">
      <div
        className={`h-full rounded-full transition-all duration-500 ease-out ${isPos ? "bg-trade-green/50" : "bg-trade-red/50"}`}
        style={{ width: `${pct * 100}%` }}
      />
    </div>
  );
}

export default function GreeksPanel({ greeks }: GreeksPanelProps) {
  if (!greeks) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-terminal-muted text-xs font-mono gap-1.5">
        <svg className="w-4 h-4 text-terminal-muted/30" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
        </svg>
        <span>Run a price to see Greeks</span>
      </div>
    );
  }

  const absValues = GREEK_META.map(({ key }) => Math.abs(greeks[key]));
  const absMax = Math.max(...absValues, 0.01);

  return (
    <div className="grid grid-cols-5 gap-2 h-full">
      {GREEK_META.map(({ key, label, symbol, color, format }) => {
        const value = greeks[key];
        const isPos = value >= 0;
        const arrow = value > 1e-10 ? "▲" : value < -1e-10 ? "▼" : "—";
        const arrowColor = value > 1e-10 ? "text-trade-green" : value < -1e-10 ? "text-trade-red" : "text-terminal-muted";

        return (
          <div
            key={key}
            className="flex flex-col bg-terminal-surface/50 border border-terminal-border rounded p-2 hover:border-terminal-muted/50 transition-colors group"
          >
            <div className="flex items-center gap-1 mb-0.5">
              <span className={`text-[10px] font-mono font-bold ${color}`}>{symbol}</span>
              <span className="text-[9px] uppercase tracking-[0.15em] text-terminal-muted">{label}</span>
            </div>
            <div className="flex items-baseline gap-1.5">
              <span className={`text-sm font-mono font-semibold tabular-nums ${color} group-hover:brightness-110 transition-all`}>
                {formatGreek(value)}
              </span>
              <span className={`text-[9px] font-mono ${arrowColor} transition-transform`}>
                {arrow}
              </span>
            </div>
            <GreekBar value={value} absMax={absMax} />
            <span className="text-[8px] text-terminal-muted/50 font-mono mt-0.5">
              {format(value)}
            </span>
          </div>
        );
      })}
    </div>
  );
}
