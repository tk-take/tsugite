import useSWR from "swr";
import type { SessionResponse, SessionStatus } from "../lib/types.ts";

const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);
const POLL_INTERVAL = 5000;

/**
 * 全セッション一覧を取得するSWRフック。
 * アクティブなセッションが存在する場合は5秒間隔でポーリングする。
 */
export function useSessions(status?: SessionStatus) {
  const key = status ? `/sessions?status=${status}` : "/sessions";
  const result = useSWR<SessionResponse[]>(key, {
    refreshInterval: (data) => {
      if (!data) return 0;
      const hasActive = data.some((s) => ACTIVE_STATUSES.has(s.status));
      return hasActive ? POLL_INTERVAL : 0;
    },
  });
  return result;
}
