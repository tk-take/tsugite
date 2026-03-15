import useSWR from "swr";
import type { SessionResponse } from "../lib/types.ts";

const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);
const POLL_INTERVAL = 5000;

export function useTaskSessions(taskId: string | null) {
  const result = useSWR<SessionResponse[]>(
    taskId ? `/tasks/${taskId}/sessions` : null,
    {
      refreshInterval: (data) => {
        if (!data) return 0;
        const hasActive = data.some((s) => ACTIVE_STATUSES.has(s.status));
        return hasActive ? POLL_INTERVAL : 0;
      },
    },
  );
  return result;
}
