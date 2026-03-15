import { type ConnectionStatus, useWebSocket } from "../providers.tsx";

export function useConnection(): ConnectionStatus {
  const { status } = useWebSocket();
  return status;
}
