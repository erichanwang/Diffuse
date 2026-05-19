import type { PricingResponse } from "../types";

interface PriceDisplayProps {
  result: PricingResponse | null;
  loading: boolean;
  error: string | null;
}

function formatPrice(value: number): string {
  return value.toFixed(6);
}

export default function PriceDisplay({ result, loading, error }: PriceDisplayProps) {
  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="flex items-center gap-2 text-terminal-muted">
          <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" fill="none" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
          <span className="text-xs font-mono">Computing...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <span className="text-xs font-mono text-trade-red">{error}</span>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="flex items-center justify-center h-full text-terminal-muted text-xs font-mono">
        Set parameters and price an option
      </div>
    );
  }

  return (
    <div className="flex items-center justify-center h-full">
      <div className="text-center">
        <div className="text-[9px] uppercase tracking-[0.2em] text-terminal-muted mb-1">
          Option Price
        </div>
        <div className="text-3xl font-mono font-bold text-trade-green tabular-nums tracking-tight">
          ${formatPrice(result.price)}
        </div>
        <div className="flex items-center justify-center gap-3 mt-1.5">
          <span className="text-[9px] text-terminal-muted font-mono">
            {result.scheme_used.toUpperCase()}
          </span>
          <span className="text-[9px] text-terminal-muted font-mono">
            Courant: {result.courant_number.toFixed(4)}
          </span>
          <span className="text-[9px] text-terminal-muted font-mono">
            ID: {result.request_id.slice(0, 8)}
          </span>
        </div>
      </div>
    </div>
  );
}
