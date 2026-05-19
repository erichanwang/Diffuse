import type { Greeks } from "../types";

interface GreeksPanelProps {
  greeks: Greeks | null;
}

const GREEK_META: { key: keyof Greeks; label: string; color: string }[] = [
  { key: "delta", label: "Δ Delta", color: "text-trade-green" },
  { key: "gamma", label: "Γ Gamma", color: "text-trade-amber" },
  { key: "theta", label: "Θ Theta", color: "text-trade-red" },
  { key: "vega", label: "V Vega", color: "text-terminal-bright" },
  { key: "rho", label: "Ρ Rho", color: "text-terminal-bright" },
];

function formatGreek(value: number): string {
  if (Math.abs(value) < 1e-10) return "0.0000";
  if (Math.abs(value) < 0.01) return value.toFixed(6);
  if (Math.abs(value) < 1) return value.toFixed(4);
  const formatted = value.toFixed(4);
  return formatted === "-0.0000" ? "0.0000" : formatted;
}

export default function GreeksPanel({ greeks }: GreeksPanelProps) {
  if (!greeks) {
    return (
      <div className="flex items-center justify-center h-full text-terminal-muted text-xs font-mono">
        Run a price to see Greeks
      </div>
    );
  }

  return (
    <div className="grid grid-cols-5 gap-2 h-full">
      {GREEK_META.map(({ key, label, color }) => (
        <div
          key={key}
          className="flex flex-col items-center justify-center bg-terminal-surface/50 border border-terminal-border rounded p-2"
        >
          <span className="text-[9px] uppercase tracking-[0.15em] text-terminal-muted mb-0.5">
            {label}
          </span>
          <span className={`text-sm font-mono font-semibold tabular-nums ${color}`}>
            {formatGreek(greeks[key])}
          </span>
        </div>
      ))}
    </div>
  );
}
