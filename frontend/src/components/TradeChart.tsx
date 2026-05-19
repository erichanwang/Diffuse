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
      <div className="flex items-center justify-center h-full text-terminal-muted text-xs font-mono">
        Trades will appear here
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

  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.25} />
            <stop offset="100%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="2 2" stroke="#1e1e2a" vertical={false} />
        <XAxis
          dataKey="index"
          tick={{ fontSize: 9, fill: "#525268", fontFamily: "'JetBrains Mono', monospace" }}
          axisLine={{ stroke: "#1e1e2a" }}
          tickLine={false}
        />
        <YAxis
          domain={[minPrice - padding, maxPrice + padding]}
          tick={{ fontSize: 9, fill: "#525268", fontFamily: "'JetBrains Mono', monospace" }}
          axisLine={false}
          tickLine={false}
          tickFormatter={(v: number) => v.toFixed(2)}
        />
        <Tooltip
          contentStyle={{
            background: "#111118",
            border: "1px solid #1e1e2a",
            borderRadius: "4px",
            fontSize: "11px",
            fontFamily: "'JetBrains Mono', monospace",
            color: "#e5e7eb",
            padding: "6px 8px",
          }}
          formatter={(value: unknown) => [typeof value === "number" ? value.toFixed(6) : String(value ?? ""), "Price"]}
          labelFormatter={(label: unknown) => `Trade #${String(label ?? "")}`}
        />
        <Area
          type="monotone"
          dataKey="price"
          stroke={color}
          strokeWidth={1.5}
          fill="url(#priceGradient)"
          dot={false}
          activeDot={{ r: 3, fill: color, stroke: "#0a0a0f", strokeWidth: 2 }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
