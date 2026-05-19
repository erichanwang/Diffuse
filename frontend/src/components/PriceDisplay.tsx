import { useEffect, useRef, useState } from "react";
import type { PricingResponse } from "../types";

interface PriceDisplayProps {
  result: PricingResponse | null;
  loading: boolean;
  error: string | null;
}

function formatPrice(value: number): string {
  return value.toFixed(6);
}

function AnimatedPrice({ price, prevPrice }: { price: number; prevPrice: number | null }) {
  const isUp = prevPrice !== null && price >= prevPrice;
  const color = prevPrice === null ? "text-trade-green" : isUp ? "text-trade-green" : "text-trade-red";

  return (
    <div className={`animate-count-up ${color} transition-colors duration-300`}>
      <div className="text-3xl font-mono font-bold tabular-nums tracking-tight">
        ${formatPrice(price)}
      </div>
      {prevPrice !== null && (
        <div className={`text-[10px] font-mono mt-0.5 ${isUp ? "text-trade-green" : "text-trade-red"}`}>
          {isUp ? "▲" : "▼"} {(price - prevPrice).toFixed(6)}
        </div>
      )}
    </div>
  );
}

export default function PriceDisplay({ result, loading, error }: PriceDisplayProps) {
  const [prevPrice, setPrevPrice] = useState<number | null>(null);
  const [flashKey, setFlashKey] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (result) {
      setPrevPrice(result.price);
      setFlashKey((k) => k + 1);
    }
  }, [result?.price]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="flex items-center gap-3 text-terminal-muted">
          <span className="relative flex h-3 w-3">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-trade-green opacity-40" />
            <span className="relative inline-flex rounded-full h-3 w-3 bg-trade-green/60" />
          </span>
          <span className="text-xs font-mono tracking-wider animate-pulse">Computing...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="flex items-center gap-2">
          <svg className="w-3.5 h-3.5 text-trade-red shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
          <span className="text-xs font-mono text-trade-red">{error}</span>
        </div>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <svg className="w-5 h-5 text-terminal-muted/30 mx-auto mb-1.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
          </svg>
          <span className="text-xs font-mono text-terminal-muted/60">Set params &amp; price</span>
        </div>
      </div>
    );
  }

  const schemeColors: Record<string, string> = {
    cn: "bg-trade-green/10 text-trade-green border-trade-green/30",
    btcs: "bg-trade-amber/10 text-trade-amber border-trade-amber/30",
    ftcs: "bg-trade-red/10 text-trade-red border-trade-red/30",
  };
  const schemeBadge = schemeColors[result.scheme_used] || "bg-terminal-surface text-terminal-muted border-terminal-border";

  return (
    <div ref={containerRef} key={flashKey} className="animate-price-flash flex items-center justify-center h-full w-full">
      <div className="text-center">
        <div className="flex items-center justify-center gap-2 mb-1.5">
          <span className="text-[9px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
            Option Price
          </span>
          <span className={`px-1.5 py-0.5 rounded text-[8px] font-mono font-semibold border ${schemeBadge}`}>
            {result.scheme_used.toUpperCase()}
          </span>
        </div>

        <AnimatedPrice price={result.price} prevPrice={prevPrice !== result.price ? prevPrice : null} />

        <div className="flex items-center justify-center gap-3 mt-2">
          <span className="text-[9px] text-terminal-muted font-mono flex items-center gap-1">
            <span className="w-1 h-1 rounded-full bg-terminal-muted/40" />
            Courant: {result.courant_number.toFixed(4)}
          </span>
          <span className="text-[9px] text-terminal-muted font-mono flex items-center gap-1">
            <span className="w-1 h-1 rounded-full bg-terminal-muted/40" />
            #{result.request_id.slice(0, 8)}
          </span>
        </div>
      </div>
    </div>
  );
}
