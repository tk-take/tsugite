import { type ConnectionStatus, useWebSocket } from "../providers.tsx";

/** WebSocketProviderのContextから接続状態を取得するシンプルなラッパー */
export function useConnection(): ConnectionStatus {
  const { status } = useWebSocket();
  return status;
}
