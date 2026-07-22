import { useCallback, useEffect, useRef, useState } from "react";
import type { ConnectionStatus, OptionParams, PricingResponse, WsMessage } from "../types";

interface UseWebSocketReturn {
  status: ConnectionStatus;
  lastResult: PricingResponse | null;
  sendPrice: (params: OptionParams) => void;
  error: string | null;
  disconnect: () => void;
  reconnect: () => void;
}

export function useWebSocket(
  baseUrl: string,
  apiKey: string,
  onTrade: (result: PricingResponse) => void,
): UseWebSocketReturn {
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const [lastResult, setLastResult] = useState<PricingResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const apiKeyRef = useRef(apiKey);
  const baseUrlRef = useRef(baseUrl);
  const onTradeRef = useRef(onTrade);
  const pendingParamsRef = useRef<OptionParams | null>(null);
  const mountedRef = useRef(true);
  const manualDisconnectRef = useRef(false);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    apiKeyRef.current = apiKey;
    baseUrlRef.current = baseUrl;
    onTradeRef.current = onTrade;
  }, [apiKey, baseUrl, onTrade]);

  // Clear any pending reconnect timeout
  const clearReconnectTimeout = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
  }, []);

  const disconnect = useCallback(() => {
    clearReconnectTimeout();
    manualDisconnectRef.current = true;
    if (wsRef.current) {
      wsRef.current.onclose = null; // prevent reconnect from firing
      wsRef.current.close(1000, "Client disconnect");
      wsRef.current = null;
    }
    setStatus("disconnected");
    setError(null);
  }, [clearReconnectTimeout]);

  const connect = useCallback(function connectSocket() {
    if (!apiKeyRef.current.trim()) return;
    if (wsRef.current?.readyState === WebSocket.OPEN || wsRef.current?.readyState === WebSocket.CONNECTING) return;

    manualDisconnectRef.current = false;
    clearReconnectTimeout();

    const wsUrl = `${baseUrlRef.current}/ws/price?token=${encodeURIComponent(apiKeyRef.current)}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    setStatus("connecting");
    setError(null);

    ws.onopen = () => {
      if (!mountedRef.current) return;
      setStatus("connected");
      if (pendingParamsRef.current) {
        ws.send(JSON.stringify(pendingParamsRef.current));
        pendingParamsRef.current = null;
      }
    };

    ws.onmessage = (event) => {
      if (!mountedRef.current) return;
      try {
        const msg: WsMessage = JSON.parse(event.data);
        if (msg.type === "price" && msg.data) {
          setLastResult(msg.data);
          onTradeRef.current(msg.data);
        } else if (msg.type === "error") {
          setError(msg.message || "WebSocket error");
        }
      } catch {
        // Ignore unparseable messages
      }
    };

    ws.onerror = () => {
      if (!mountedRef.current) return;
      setStatus("error");
      setError("WebSocket connection error");
    };

    ws.onclose = (event) => {
      if (!mountedRef.current) return;
      wsRef.current = null;
      setStatus("disconnected");

      // Auto-reconnect on unexpected close (uses ref to avoid stale closure)
      if (!manualDisconnectRef.current && event.code !== 1000 && apiKeyRef.current.trim()) {
        reconnectTimeoutRef.current = setTimeout(() => {
          connectSocket();
        }, 3000);
      }
    };
  }, [clearReconnectTimeout]);

  const reconnect = useCallback(() => {
    disconnect();
    // Wait for the socket to fully close, then reconnect via onclose
    // The onclose was set to null by disconnect(), so we manually schedule connect
    manualDisconnectRef.current = false;
    setTimeout(() => {
      connect();
    }, 150);
  }, [disconnect, connect]);

  const sendPrice = useCallback(
    (params: OptionParams) => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify(params));
      } else {
        pendingParamsRef.current = params;
        if (!manualDisconnectRef.current) {
          connect();
        }
      }
    },
    [connect],
  );

  // Auto-connect on mount when apiKey is set
  useEffect(() => {
    mountedRef.current = true;
    manualDisconnectRef.current = false;
    if (apiKey.trim()) {
      connect();
    }
    return () => {
      mountedRef.current = false;
      clearReconnectTimeout();
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close(1000, "Component unmount");
        wsRef.current = null;
      }
    };
  }, [apiKey, connect, clearReconnectTimeout]);

  return { status, lastResult, sendPrice, error, disconnect, reconnect };
}
