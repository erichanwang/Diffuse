import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TradeRecord } from "../types";

interface TradeChartProps {
  trades: TradeRecord[];
}

export default function TradeChart({ trades }: TradeChartProps) {
  if (trades.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-terminal-muted text-xs font-mono gap-1.5">
        <svg className="w-5 h-5 text-terminal-muted/30" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <polyline points="22 7 13.5 15.5 8.5 10.5 2 17" />
          <polyline points="16 7 22 7 22 13" />
        </svg>
        <span>Pricing runs will appear here</span>
      </div>
    );
  }

  const chartData = trades.map((t, i) => ({
    index: i + 1,
    price: t.result.price,
    time: new Date(t.timestamp).toLocaleTimeString("en-US", { hour12: false }),
  }));

  const prices = trades.map((t) => t.result.price);
  const minPrice = Math.min(...prices);
  const maxPrice = Math.max(...prices);
  const padding = (maxPrice - minPrice) * 0.1 || 0.5;
  const isUp = trades.length >= 2 && trades[trades.length - 1].result.price >= trades[trades.length - 2].result.price;
  const color = isUp ? "#00e676" : "#ff1744";
  const colorDim = isUp ? "rgba(0,230,118,0.15)" : "rgba(255,23,68,0.15)";

  const latestPrice = trades[trades.length - 1].result.price;
  const firstPrice = trades[0].result.price;
  const pctChange = ((latestPrice - firstPrice) / firstPrice * 100).toFixed(2);

  return (
    <div className="relative w-full h-full flex flex-col">
      {/* Mini stats bar */}
      <div className="flex items-center gap-3 mb-1 text-[9px] font-mono shrink-0">
        <span className="text-terminal-muted">
          Latest: <span className={isUp ? "text-trade-green" : "text-trade-red"}>{latestPrice.toFixed(4)}</span>
        </span>
        <span className={isUp ? "text-trade-green" : "text-trade-red"}>
          {isUp ? "▲" : "▼"} {pctChange}%
        </span>
        <span className="text-terminal-muted">
          Range: {minPrice.toFixed(2)} – {maxPrice.toFixed(2)}
        </span>
      </div>

      {/* Chart */}
      <div className="flex-1 min-h-0">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.25} />
                <stop offset="100%" stopColor={color} stopOpacity={0} />
              </linearGradient>
              <filter id="glow">
                <feGaussianBlur stdDeviation="2" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>
            <CartesianGrid strokeDasharray="2 2" stroke="#1e1e2a" vertical={false} />
            <XAxis
              dataKey="index"
              tick={{ fontSize: 9, fill: "#525268", fontFamily: "'JetBrains Mono', monospace" }}
              axisLine={{ stroke: "#1e1e2a" }}
              tickLine={false}
              minTickGap={5}
            />
            <YAxis
              domain={[minPrice - padding, maxPrice + padding]}
              tick={{ fontSize: 9, fill: "#525268", fontFamily: "'JetBrains Mono', monospace" }}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v: number) => v.toFixed(2)}
              width={45}
            />
            <Tooltip
              contentStyle={{
                background: "#111118",
                border: `1px solid ${colorDim}`,
                borderRadius: "4px",
                fontSize: "11px",
                fontFamily: "'JetBrains Mono', monospace",
                color: "#e5e7eb",
                padding: "6px 8px",
                boxShadow: `0 0 12px ${colorDim}`,
              }}
              formatter={(value: unknown) => [typeof value === "number" ? value.toFixed(6) : String(value ?? ""), "Price"]}
              labelFormatter={(label: unknown) => `Run #${String(label ?? "")}`}
            />
            <Area
              type="monotone"
              dataKey="price"
              stroke={color}
              strokeWidth={1.5}
              fill="url(#priceGradient)"
              dot={false}
              activeDot={{ r: 3, fill: color, stroke: "#0a0a0f", strokeWidth: 2, filter: "url(#glow)" }}
              animationDuration={300}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
