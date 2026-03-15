import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { SWRConfig } from "swr";
import { fetcher } from "./lib/api.ts";
import {
  INITIAL_RECONNECT_DELAY_MS,
  MAX_RECONNECT_DELAY_MS,
  MAX_RECONNECT_RETRIES,
  WS_EVENTS_URL,
} from "./lib/constants.ts";
import type { WsEvent } from "./lib/types.ts";

export type ConnectionStatus = "connected" | "reconnecting" | "disconnected";
type WsMessageHandler = (event: WsEvent) => void;

interface WebSocketContextValue {
  status: ConnectionStatus;
  subscribe: (handler: WsMessageHandler) => () => void;
}

const WebSocketContext = createContext<WebSocketContextValue | null>(null);

export function useWebSocket(): WebSocketContextValue {
  const ctx = useContext(WebSocketContext);
  if (!ctx)
    throw new Error("useWebSocket must be used within WebSocketProvider");
  return ctx;
}

function WebSocketProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const wsRef = useRef<WebSocket | null>(null);
  const handlersRef = useRef<Set<WsMessageHandler>>(new Set());
  const retriesRef = useRef(0);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | undefined>(
    undefined,
  );

  const subscribe = useCallback((handler: WsMessageHandler) => {
    handlersRef.current.add(handler);
    return () => {
      handlersRef.current.delete(handler);
    };
  }, []);

  useEffect(() => {
    function connect() {
      const ws = new WebSocket(WS_EVENTS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setStatus("connected");
        retriesRef.current = 0;
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as WsEvent;
          for (const handler of handlersRef.current) {
            handler(data);
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        wsRef.current = null;
        if (retriesRef.current >= MAX_RECONNECT_RETRIES) {
          setStatus("disconnected");
          return;
        }
        setStatus("reconnecting");
        const delay = Math.min(
          INITIAL_RECONNECT_DELAY_MS * 2 ** retriesRef.current,
          MAX_RECONNECT_DELAY_MS,
        );
        retriesRef.current += 1;
        reconnectTimerRef.current = setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();

    return () => {
      clearTimeout(reconnectTimerRef.current);
      wsRef.current?.close();
    };
  }, []);

  return (
    <WebSocketContext.Provider value={{ status, subscribe }}>
      {children}
    </WebSocketContext.Provider>
  );
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <SWRConfig value={{ fetcher, revalidateOnFocus: false }}>
      <WebSocketProvider>{children}</WebSocketProvider>
    </SWRConfig>
  );
}
