import { useEffect } from "react";
import { useSWRConfig } from "swr";
import { useWebSocket } from "../providers.tsx";

/**
 * WebSocketイベントを購読し、全イベントで /tasks, /sessions のSWRキャッシュを一律無効化するフック。
 * アプリルートに1つだけ配置する。localhost環境のため無効化コストは極めて低い。
 */
export function useTaskEvents() {
  const { mutate } = useSWRConfig();
  const { subscribe } = useWebSocket();

  useEffect(() => {
    const unsubscribe = subscribe(() => {
      mutate(
        (key: unknown) =>
          typeof key === "string" &&
          (key.startsWith("/tasks") || key.startsWith("/sessions")),
      );
    });

    return unsubscribe;
  }, [mutate, subscribe]);
}
