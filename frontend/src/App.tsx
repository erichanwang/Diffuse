import { useCallback, useEffect, useRef, useState } from "react";
import ApiKeyInput from "./components/ApiKeyInput";
import GreeksPanel from "./components/GreeksPanel";
import HowItWorks from "./components/HowItWorks";
import ParamsForm from "./components/ParamsForm";
import PriceDisplay from "./components/PriceDisplay";
import SurfacePlot3D from "./components/SurfacePlot3D";
import TradeChart from "./components/TradeChart";
import { useWebSocket } from "./hooks/useWebSocket";
import type {
  ConnectionStatus,
  OptionParams,
  PricingResponse,
  SurfaceData,
  SurfaceRequest,
  TradeRecord,
} from "./types";

const DEFAULT_PARAMS: OptionParams = {
  option_type: "european_call",
  S0: 100,
  K: 100,
  r: 0.05,
  q: 0,
  sigma: 0.2,
  T: 1,
  scheme: "cn",
  N_x: 500,
  N_t: 500,
};

const DEFAULT_SURFACE: SurfaceRequest = {
  option_type: "european_call",
  S0: 100,
  r: 0.05,
  q: 0,
  sigma: 0.2,
  scheme: "cn",
  N_x: 150,
  N_t: 150,
  K_min: 70,
  K_max: 130,
  K_steps: 12,
  T_min: 0.1,
  T_max: 2.0,
  T_steps: 8,
};

const API_BASE = "http://localhost:8000";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function generateId(): string {
  return crypto.randomUUID();
}

function buildWsUrl(baseUrl: string) {
  return baseUrl.replace(/^http/, "ws");
}

// ---------------------------------------------------------------------------
// useOptionPricing hook (supports both fetch and WebSocket modes)
// ---------------------------------------------------------------------------

function useOptionPricing(apiKey: string, baseUrl: string, useWs: boolean) {
  const [params, setParams] = useState<OptionParams>(DEFAULT_PARAMS);
  const [result, setResult] = useState<PricingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [trades, setTrades] = useState<TradeRecord[]>([]);
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const [autoPrice, setAutoPrice] = useState(false);

  const apiKeyRef = useRef(apiKey);
  const baseUrlRef = useRef(baseUrl);
  const paramsRef = useRef(params);
  apiKeyRef.current = apiKey;
  baseUrlRef.current = baseUrl;
  paramsRef.current = params;
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const paramsRefForTrade = useRef(params);
  paramsRefForTrade.current = params;

  const addTrade = useCallback(
    (data: PricingResponse) => {
      setResult(data);
      setStatus("connected");
      const trade: TradeRecord = {
        id: data.request_id || generateId(),
        timestamp: Date.now(),
        params: { ...paramsRefForTrade.current },
        result: data,
      };
      setTrades((prev) => {
        const next = [...prev, trade];
        return next.length > 50 ? next.slice(-50) : next;
      });
    },
    [],
  );

  // WebSocket mode
  const ws = useWebSocket(buildWsUrl(baseUrl), apiKey, addTrade);

  // Fetch mode
  const doPriceFetch = useCallback(
    async (currentParams: OptionParams) => {
      if (!apiKeyRef.current.trim()) {
        setError("API key required");
        setStatus("error");
        return;
      }
      setLoading(true);
      setError(null);
      setStatus("connecting");
      try {
        const response = await fetch(`${baseUrlRef.current}/price`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${apiKeyRef.current}`,
          },
          body: JSON.stringify(currentParams),
        });
        if (!response.ok) {
          const text = await response.text();
          throw new Error(`${response.status}: ${text || response.statusText}`);
        }
        const data: PricingResponse = await response.json();
        addTrade(data);
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Request failed";
        setError(message);
        setStatus("error");
      } finally {
        setLoading(false);
      }
    },
    [addTrade],
  );

  const doPrice = useCallback(
    (currentParams: OptionParams) => {
      if (useWs) {
        ws.sendPrice(currentParams);
        setStatus("connecting");
        setError(null);
      } else {
        doPriceFetch(currentParams);
      }
    },
    [useWs, ws, doPriceFetch],
  );

  // Auto-price
  useEffect(() => {
    if (autoPrice && apiKeyRef.current.trim()) {
      doPrice(paramsRef.current);
      intervalRef.current = setInterval(() => {
        doPrice(paramsRef.current);
      }, 5000);
    } else {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [autoPrice, doPrice]);

  const effectiveStatus = useWs ? ws.status : status;

  return {
    params,
    setParams,
    result,
    loading,
    error: error || ws.error,
    trades,
    status: effectiveStatus,
    autoPrice,
    setAutoPrice,
    doPrice,
    clearTrades: () => {
      setTrades([]);
      setResult(null);
      setError(null);
    },
    wsDisconnect: ws.disconnect,
    wsReconnect: ws.reconnect,
  };
}

// ---------------------------------------------------------------------------
// useSurface hook
// ---------------------------------------------------------------------------

function useSurface(apiKey: string, baseUrl: string) {
  const [surfaceReq, setSurfaceReq] = useState<SurfaceRequest>(DEFAULT_SURFACE);
  const [surfaceData, setSurfaceData] = useState<SurfaceData | null>(null);
  const [surfaceLoading, setSurfaceLoading] = useState(false);
  const [surfaceError, setSurfaceError] = useState<string | null>(null);

  const apiKeyRef = useRef(apiKey);
  const baseUrlRef = useRef(baseUrl);
  apiKeyRef.current = apiKey;
  baseUrlRef.current = baseUrl;

  const computeSurface = useCallback(async () => {
    if (!apiKeyRef.current.trim()) {
      setSurfaceError("API key required");
      return;
    }
    setSurfaceLoading(true);
    setSurfaceError(null);
    try {
      const response = await fetch(`${baseUrlRef.current}/surface`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${apiKeyRef.current}`,
        },
        body: JSON.stringify(surfaceReq),
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(`${response.status}: ${text || response.statusText}`);
      }
      const data: SurfaceData = await response.json();
      setSurfaceData(data);
    } catch (err) {
      setSurfaceError(
        err instanceof Error ? err.message : "Surface request failed",
      );
    } finally {
      setSurfaceLoading(false);
    }
  }, [surfaceReq]);

  return {
    surfaceReq,
    setSurfaceReq,
    surfaceData,
    surfaceLoading,
    surfaceError,
    computeSurface,
  };
}

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------

export default function App() {
  const [apiKey, setApiKey] = useState(
    () => localStorage.getItem("diffuse_api_key") || "",
  );
  const [baseUrl, setBaseUrl] = useState(
    () => localStorage.getItem("diffuse_api_url") || API_BASE,
  );
  const [useWs, setUseWs] = useState(
    () => localStorage.getItem("diffuse_use_ws") === "true",
  );
  const [showSurface, setShowSurface] = useState(false);
  const [showAbout, setShowAbout] = useState(false);

  const {
    params,
    setParams,
    result,
    loading,
    error,
    trades,
    status,
    autoPrice,
    setAutoPrice,
    doPrice,
    clearTrades,
    wsDisconnect,
    wsReconnect,
  } = useOptionPricing(apiKey, baseUrl, useWs);

  const {
    surfaceReq,
    setSurfaceReq,
    surfaceData,
    surfaceLoading,
    surfaceError,
    computeSurface,
  } = useSurface(apiKey, baseUrl);

  // Persist settings
  useEffect(() => {
    localStorage.setItem("diffuse_api_key", apiKey);
  }, [apiKey]);
  useEffect(() => {
    localStorage.setItem("diffuse_api_url", baseUrl);
  }, [baseUrl]);
  useEffect(() => {
    localStorage.setItem("diffuse_use_ws", String(useWs));
  }, [useWs]);

  const statusColor = {
    disconnected: "bg-terminal-muted",
    connecting: "bg-trade-amber",
    connected: "bg-trade-green",
    error: "bg-trade-red",
  }[status];

  return (
    <div className="min-h-screen bg-terminal-bg text-terminal-text font-sans flex flex-col">
      {/* Header */}
      <header className="border-b border-terminal-border px-4 py-2 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <h1 className="text-sm font-mono font-bold text-trade-green tracking-tight">
            DIFFUSE
          </h1>
          <div className="hidden sm:flex flex-col">
            <span className="text-[9px] text-terminal-muted uppercase tracking-[0.2em] font-mono">
              Quantitative Finance Engine
            </span>
            <span className="text-[8px] text-terminal-muted/60 font-mono">
              Heat Equation PDE · Option Pricing · Market Analysis
            </span>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5">
            <span
              className={`w-2 h-2 rounded-full ${statusColor} live-dot`}
            />
            <span className="text-[10px] text-terminal-muted font-mono uppercase">
              {status}
            </span>
          </div>
          <span className="text-[10px] text-terminal-muted font-mono">
            {trades.length} trades
          </span>
        </div>
      </header>

      {/* Main content */}
      <main className="flex-1 flex flex-col gap-3 p-4 max-w-6xl mx-auto w-full">
        {/* Connection bar */}
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex-1 min-w-[250px]">
            <ApiKeyInput apiKey={apiKey} onApiKeyChange={setApiKey} />
          </div>
          <input
            type="text"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            className="w-[200px] bg-terminal-surface border border-terminal-border rounded px-3 py-1.5 text-xs font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50 transition-colors"
            placeholder="http://localhost:8000"
          />
          <button
            onClick={() => setUseWs(!useWs)}
            className={`px-2 py-1.5 border text-[10px] font-mono rounded transition-colors ${
              useWs
                ? "border-trade-amber text-trade-amber bg-trade-amber/10"
                : "border-terminal-border text-terminal-muted hover:border-terminal-muted"
            }`}
            title="Toggle WebSocket streaming vs REST polling"
          >
            {useWs ? "WS" : "REST"}
          </button>
          {useWs && (
            <>
              <button
                onClick={wsDisconnect}
                className="px-2 py-1.5 border border-trade-red text-trade-red text-[10px] font-mono rounded hover:bg-trade-red/10 transition-colors"
                title="Disconnect WebSocket"
              >
                Disconnect
              </button>
              <button
                onClick={wsReconnect}
                className="px-2 py-1.5 border border-trade-green text-trade-green text-[10px] font-mono rounded hover:bg-trade-green/10 transition-colors"
                title="Reconnect WebSocket"
              >
                Reconnect
              </button>
            </>
          )}
        </div>

        {/* Parameters */}
        <section className="border border-terminal-border rounded bg-terminal-surface/30 p-3">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <span className="w-1 h-3 rounded-full bg-trade-green/60" />
              <h2 className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
                Parameters
              </h2>
            </div>
            <span className="text-[8px] text-terminal-muted/40 font-mono">
              {params.option_type} · {params.scheme.toUpperCase()}
            </span>
          </div>
          <ParamsForm
            params={params}
            onChange={setParams}
            disabled={loading}
          />
        </section>

        {/* Action buttons */}
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={() => doPrice(params)}
            disabled={loading || !apiKey.trim()}
            className="px-4 py-1.5 bg-trade-green text-black text-xs font-mono font-semibold rounded hover:bg-trade-green-dim hover:shadow-[0_0_12px_rgba(0,230,118,0.3)] active:scale-[0.98] transition-all disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:shadow-none disabled:active:scale-100"
          >
            {loading ? (
              <span className="flex items-center gap-1.5">
                <svg className="animate-spin h-3 w-3" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                PRICING
              </span>
            ) : (
              "PRICE"
            )}
          </button>
          <button
            onClick={() => setAutoPrice(!autoPrice)}
            className={`px-4 py-1.5 border text-xs font-mono font-semibold rounded transition-all active:scale-95 ${
              autoPrice
                ? "border-trade-green text-trade-green bg-trade-green/10 hover:bg-trade-green/20"
                : "border-terminal-border text-terminal-muted hover:border-terminal-muted hover:text-terminal-bright"
            }`}
          >
            {autoPrice ? "\u25a0 STOP" : "\u25b6 AUTO"}
          </button>
          <button
            onClick={clearTrades}
            className="px-3 py-1.5 border border-terminal-border rounded text-xs font-mono text-terminal-muted hover:text-terminal-bright hover:border-terminal-muted transition-all active:scale-95"
          >
            Clear
          </button>
          <button
            onClick={() => setShowSurface(!showSurface)}
            className={`px-3 py-1.5 border text-xs font-mono rounded transition-all active:scale-95 ${
              showSurface
                ? "border-trade-green text-trade-green bg-trade-green/10 hover:bg-trade-green/20"
                : "border-terminal-border text-terminal-muted hover:border-terminal-muted hover:text-terminal-bright"
            }`}
          >
            {showSurface ? "\u25bc Surface" : "\u25b6 Surface"}
          </button>
          <button
            onClick={() => setShowAbout(!showAbout)}
            className={`px-3 py-1.5 border text-xs font-mono rounded transition-all active:scale-95 ml-auto ${
              showAbout
                ? "border-terminal-bright text-terminal-bright bg-terminal-surface/50"
                : "border-terminal-border text-terminal-muted hover:border-terminal-muted hover:text-terminal-bright"
            }`}
            title="Learn how the quantitative finance engine works"
          >
            {showAbout ? "\u25bc How It Works" : "\u24d8 About"}
          </button>
          {autoPrice && (
            <span className="text-[10px] text-trade-amber font-mono animate-pulse flex items-center gap-1">
              <span className="relative flex h-1.5 w-1.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-trade-amber opacity-60" />
                <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-trade-amber" />
              </span>
              {useWs ? "WS streaming" : "Polling 5s"}
            </span>
          )}
        </div>

        {/* How It Works panel */}
        {showAbout && (
          <section className="animate-slide-down">
            <HowItWorks />
          </section>
        )}

        {/* Surface panel */}
        {showSurface && (
          <section className="border border-terminal-border rounded bg-terminal-surface/30 p-3 animate-fade-in">
            <div className="flex items-center gap-2 mb-3">
              <span className="w-1 h-3 rounded-full bg-trade-amber/60" />
              <h2 className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
                Price Surface
              </h2>
            </div>
            <div className="flex items-end gap-3 mb-3 flex-wrap">
              <div className="flex flex-col gap-0.5">
                <label className="text-[8px] uppercase text-terminal-muted">S0</label>
                <input
                  type="number"
                  value={surfaceReq.S0}
                  onChange={(e) => setSurfaceReq({ ...surfaceReq, S0: parseFloat(e.target.value) || surfaceReq.S0 })}
                  className="w-[70px] bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[10px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50"
                />
              </div>
              <div className="flex flex-col gap-0.5">
                <label className="text-[8px] uppercase text-terminal-muted">Sigma</label>
                <input
                  type="number"
                  value={surfaceReq.sigma}
                  onChange={(e) => setSurfaceReq({ ...surfaceReq, sigma: parseFloat(e.target.value) || surfaceReq.sigma })}
                  step="0.05"
                  className="w-[70px] bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[10px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50"
                />
              </div>
              <div className="flex flex-col gap-0.5">
                <label className="text-[8px] uppercase text-terminal-muted">K Range</label>
                <div className="flex gap-1">
                  <input
                    type="number"
                    value={surfaceReq.K_min}
                    onChange={(e) => setSurfaceReq({ ...surfaceReq, K_min: parseFloat(e.target.value) || surfaceReq.K_min })}
                    className="w-[60px] bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[10px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50"
                  />
                  <span className="text-terminal-muted text-[10px] self-center">-</span>
                  <input
                    type="number"
                    value={surfaceReq.K_max}
                    onChange={(e) => setSurfaceReq({ ...surfaceReq, K_max: parseFloat(e.target.value) || surfaceReq.K_max })}
                    className="w-[60px] bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[10px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50"
                  />
                </div>
              </div>
              <div className="flex flex-col gap-0.5">
                <label className="text-[8px] uppercase text-terminal-muted">T Range</label>
                <div className="flex gap-1">
                  <input
                    type="number"
                    value={surfaceReq.T_min}
                    onChange={(e) => setSurfaceReq({ ...surfaceReq, T_min: parseFloat(e.target.value) || surfaceReq.T_min })}
                    step="0.05"
                    className="w-[55px] bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[10px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50"
                  />
                  <span className="text-terminal-muted text-[10px] self-center">-</span>
                  <input
                    type="number"
                    value={surfaceReq.T_max}
                    onChange={(e) => setSurfaceReq({ ...surfaceReq, T_max: parseFloat(e.target.value) || surfaceReq.T_max })}
                    step="0.1"
                    className="w-[55px] bg-terminal-surface border border-terminal-border rounded px-2 py-1 text-[10px] font-mono text-terminal-bright focus:outline-none focus:border-trade-green/50"
                  />
                </div>
              </div>
              <button
                onClick={computeSurface}
                disabled={surfaceLoading || !apiKey.trim()}
                className="px-3 py-1.5 bg-trade-amber text-black text-[10px] font-mono font-semibold rounded hover:brightness-110 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
              >
                Compute
              </button>
            </div>
            <div className="h-[380px]">
              <SurfacePlot3D
                data={surfaceData}
                loading={surfaceLoading}
                error={surfaceError}
              />
            </div>
          </section>
        )}

        {/* Price + Chart row */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 flex-1 min-h-0">
          {/* Price panel */}
          <div className="border border-terminal-border rounded bg-terminal-surface/30 p-3 flex items-center justify-center min-h-[120px]">
            <PriceDisplay
              result={result}
              loading={loading}
              error={error}
            />
          </div>

          {/* Chart panel */}
          <div className="lg:col-span-2 border border-terminal-border rounded bg-terminal-surface/30 p-3 min-h-[200px]">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <span className="w-1 h-3 rounded-full bg-trade-green/60" />
                <h2 className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
                  Trade History
                </h2>
              </div>
              {trades.length > 0 && (
                <span className="text-[9px] text-terminal-muted font-mono">
                  {trades[0].params.S0}\u2192
                  {trades[trades.length - 1].result.price.toFixed(4)}
                </span>
              )}
            </div>
            <div className="h-[180px]">
              <TradeChart trades={trades} />
            </div>
          </div>
        </div>

        {/* Greeks panel */}
        <section className="border border-terminal-border rounded bg-terminal-surface/30 p-3">
          <div className="flex items-center gap-2 mb-3">
            <span className="w-1 h-3 rounded-full bg-trade-amber/60" />
            <h2 className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
              Greeks — Risk Sensitivities
            </h2>
          </div>
          <GreeksPanel greeks={result?.greeks ?? null} />
        </section>

        {/* Trade log */}
        {trades.length > 0 && (
          <section className="border border-terminal-border rounded bg-terminal-surface/30 p-3 animate-fade-in">
            <div className="flex items-center gap-2 mb-2">
              <span className="w-1 h-3 rounded-full bg-terminal-muted/50" />
              <h2 className="text-[10px] uppercase tracking-[0.2em] text-terminal-muted font-medium">
                Trade Log
              </h2>
            </div>
            <div className="max-h-[160px] overflow-y-auto">
              <table className="w-full text-[10px] font-mono">
                <thead>
                  <tr className="text-terminal-muted border-b border-terminal-border">
                    <th className="text-left py-1 pr-2 font-normal">Time</th>
                    <th className="text-left py-1 pr-2 font-normal">Type</th>
                    <th className="text-right py-1 pr-2 font-normal">S0</th>
                    <th className="text-right py-1 pr-2 font-normal">K</th>
                    <th className="text-right py-1 pr-2 font-normal">\u03c3</th>
                    <th className="text-right py-1 pr-2 font-normal">T</th>
                    <th className="text-right py-1 font-normal">Price</th>
                  </tr>
                </thead>
                <tbody>
                  {[...trades].reverse().map((trade) => (
                    <tr
                      key={trade.id}
                      className="border-b border-terminal-border/50 hover:bg-terminal-surface/50"
                    >
                      <td className="py-1 pr-2 text-terminal-muted">
                        {new Date(trade.timestamp).toLocaleTimeString("en-US", {
                          hour12: false,
                        })}
                      </td>
                      <td className="py-1 pr-2">
                        {trade.params.option_type.replace(/_/g, " ")}
                      </td>
                      <td className="py-1 pr-2 text-right tabular-nums">
                        {trade.params.S0}
                      </td>
                      <td className="py-1 pr-2 text-right tabular-nums">
                        {trade.params.K}
                      </td>
                      <td className="py-1 pr-2 text-right tabular-nums">
                        {trade.params.sigma.toFixed(2)}
                      </td>
                      <td className="py-1 pr-2 text-right tabular-nums">
                        {trade.params.T.toFixed(2)}
                      </td>
                      <td className="py-1 text-right tabular-nums text-trade-green font-semibold">
                        {trade.result.price.toFixed(4)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-terminal-border px-4 py-1.5 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <span className="text-[9px] text-terminal-muted font-mono">
            Diffuse v1.0.0
          </span>
          <span className="text-[8px] text-terminal-muted/50 font-mono hidden sm:inline">
            Quant Finance · Heat Equation PDE · Crank-Nicolson Solver
          </span>
        </div>
        <span className="text-[9px] text-terminal-muted font-mono">
          {useWs ? `ws://${baseUrl.replace(/^https?:\/\//, "")}` : baseUrl}
        </span>
      </footer>
    </div>
  );
}
