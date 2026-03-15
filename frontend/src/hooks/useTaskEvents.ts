import { useEffect } from "react";
import { useSWRConfig } from "swr";
import { useWebSocket } from "../providers.tsx";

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
