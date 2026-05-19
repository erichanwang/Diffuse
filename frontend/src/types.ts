export interface OptionParams {
  option_type: "european_call" | "european_put" | "american_put" | "barrier_call" | "barrier_put";
  S0: number;
  K: number;
  r: number;
  q: number;
  sigma: number;
  T: number;
  scheme: "cn" | "ftcs" | "btcs";
  N_x: number;
  N_t: number;
}

export interface Greeks {
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
  rho: number;
}

export interface PricingResponse {
  price: number;
  greeks: Greeks;
  scheme_used: string;
  courant_number: number;
  request_id: string;
}

export interface TradeRecord {
  id: string;
  timestamp: number;
  params: OptionParams;
  result: PricingResponse;
}

export type ConnectionStatus = "disconnected" | "connecting" | "connected" | "error";

// ---------------------------------------------------------------------------
// Surface chart types
// ---------------------------------------------------------------------------

export interface SurfaceRequest {
  option_type: string;
  S0: number;
  r: number;
  q: number;
  sigma: number;
  scheme: string;
  N_x: number;
  N_t: number;
  K_min: number;
  K_max: number;
  K_steps: number;
  T_min: number;
  T_max: number;
  T_steps: number;
}

export interface SurfacePoint {
  strike: number;
  maturity: number;
  price: number | null;
}

export interface SurfaceData {
  strikes: number[];
  maturities: number[];
  points: SurfacePoint[];
  option_type: string;
  S0: number;
  sigma: number;
  r: number;
}

// ---------------------------------------------------------------------------
// WebSocket types
// ---------------------------------------------------------------------------

export interface WsMessage {
  type: "connected" | "price" | "error";
  message?: string;
  data?: PricingResponse;
}
