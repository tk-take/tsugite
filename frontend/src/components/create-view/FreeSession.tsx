/**
 * フリーセッション管理コンポーネント。
 * タスクに紐づかないClaude Codeセッションを起動・一覧表示・操作する。
 * レイアウト: 左にターミナル、右にセッション履歴リスト。
 * 24時間以上経過したfinishedセッションは非表示。
 */
import { useCallback, useEffect, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { api } from "../../lib/api.ts";
import type {
  SessionResponse,
  SessionStatusChangedEvent,
} from "../../lib/types.ts";
import { useWebSocket } from "../../providers.tsx";
import { TerminalPane } from "../task-view/TerminalPane.tsx";
import { StatusBadge } from "../ui/StatusBadge.tsx";

const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);
const POLL_INTERVAL = 5000;
/** finishedセッションを非表示にするまでの時間（ミリ秒） */
const HIDE_AFTER_MS = 24 * 60 * 60 * 1000;

/** 日付文字列を「HH:mm」または「MM/DD HH:mm」形式にフォーマット */
function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  const now = new Date();
  const isToday = d.toDateString() === now.toDateString();
  if (isToday) {
    return d.toLocaleString("ja-JP", { hour: "2-digit", minute: "2-digit" });
  }
  return d.toLocaleString("ja-JP", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** 古いfinishedセッションを除外する */
function filterRecentSessions(sessions: SessionResponse[]): SessionResponse[] {
  const cutoff = Date.now() - HIDE_AFTER_MS;
  return sessions.filter((s) => {
    if (ACTIVE_STATUSES.has(s.status)) return true;
    const endedAt = s.ended_at ? new Date(s.ended_at).getTime() : 0;
    const startedAt = new Date(s.started_at).getTime();
    return (endedAt || startedAt) > cutoff;
  });
}

export function FreeSession() {
  const { mutate } = useSWRConfig();
  const { subscribe } = useWebSocket();

  const { data: rawSessions } = useSWR<SessionResponse[]>("/sessions/free", {
    refreshInterval: (data) => {
      if (!data) return 0;
      const hasActive = data.some((s) => ACTIVE_STATUSES.has(s.status));
      return hasActive ? POLL_INTERVAL : 0;
    },
  });

  const sessions = rawSessions ? filterRecentSessions(rawSessions) : undefined;

  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(
    null,
  );
  const [starting, setStarting] = useState(false);
  const [finishingId, setFinishingId] = useState<string | null>(null);
  const [resumingId, setResumingId] = useState<string | null>(null);

  // WebSocketイベントでSWR再検証
  useEffect(() => {
    const unsubscribe = subscribe((event) => {
      if (event.type === "session_status_changed") {
        const data = (event as SessionStatusChangedEvent).data;
        if (data) {
          mutate("/sessions/free");
        }
      }
    });
    return unsubscribe;
  }, [subscribe, mutate]);

  // 自動選択: アクティブセッションがあればそれを選択
  useEffect(() => {
    if (!sessions || sessions.length === 0) {
      setSelectedSessionId(null);
      return;
    }
    if (selectedSessionId && sessions.some((s) => s.id === selectedSessionId)) {
      return;
    }
    const active = sessions.find((s) => ACTIVE_STATUSES.has(s.status));
    setSelectedSessionId(active ? active.id : sessions[0].id);
  }, [sessions, selectedSessionId]);

  const selectedSession =
    sessions?.find((s) => s.id === selectedSessionId) ?? null;

  const revalidate = useCallback(() => {
    mutate(
      (key: unknown) => typeof key === "string" && key.startsWith("/sessions"),
    );
  }, [mutate]);

  const handleCreate = useCallback(async () => {
    setStarting(true);
    try {
      const res = await api.post<SessionResponse>("/sessions/free");
      setSelectedSessionId(res.id);
      revalidate();
    } catch {
      // ignore
    } finally {
      setStarting(false);
    }
  }, [revalidate]);

  const handleFinish = useCallback(
    async (sessionId: string) => {
      setFinishingId(sessionId);
      try {
        await api.post(`/sessions/${sessionId}/finish`);
        revalidate();
      } catch {
        // ignore
      } finally {
        setFinishingId(null);
      }
    },
    [revalidate],
  );

  const handleResume = useCallback(
    async (sessionId: string) => {
      setResumingId(sessionId);
      try {
        await api.post(`/sessions/${sessionId}/resume`);
        revalidate();
      } catch {
        // ignore
      } finally {
        setResumingId(null);
      }
    },
    [revalidate],
  );

  const canFinish = (s: SessionResponse) => ACTIVE_STATUSES.has(s.status);
  const canResume = (s: SessionResponse) =>
    s.claude_session_id !== null &&
    (s.status === "stopped" || s.status === "finished");

  return (
    <div className="flex h-full">
      {/* 左: ターミナル */}
      <div className="flex-1 min-w-0 flex flex-col">
        <div className="flex-1 min-h-0">
          <TerminalPane session={selectedSession} />
        </div>
      </div>

      {/* 右: セッション履歴リスト */}
      <div className="w-64 shrink-0 border-l border-border flex flex-col bg-bg-warm">
        <div className="px-3 py-3 border-b border-border">
          <button
            type="button"
            onClick={handleCreate}
            disabled={starting}
            className="w-full px-3 py-2 text-sm bg-accent text-white rounded-lg hover:opacity-90 disabled:opacity-50"
          >
            {starting ? "起動中..." : "+ 新規セッション"}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {sessions?.map((s) => (
            <button
              type="button"
              key={s.id}
              onClick={() => setSelectedSessionId(s.id)}
              className={`w-full text-left px-3 py-2.5 border-b border-border transition-colors ${
                s.id === selectedSessionId
                  ? "bg-bg-card"
                  : "hover:bg-bg-card/50"
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-xs text-text">
                  {s.tmux_name}
                </span>
                <StatusBadge status={s.status} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-text2">
                  {formatDate(s.started_at)}
                </span>
                <div className="flex gap-1">
                  {canResume(s) && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleResume(s.id);
                      }}
                      disabled={resumingId !== null}
                      className="text-xs px-1.5 py-0.5 rounded border border-accent text-accent hover:bg-accent hover:text-white transition-colors disabled:opacity-50"
                    >
                      {resumingId === s.id ? "..." : "再開"}
                    </button>
                  )}
                  {canFinish(s) && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleFinish(s.id);
                      }}
                      disabled={finishingId !== null}
                      className="text-xs px-1.5 py-0.5 rounded border border-border text-text2 hover:bg-bg-warm transition-colors disabled:opacity-50"
                    >
                      {finishingId === s.id ? "..." : "終了"}
                    </button>
                  )}
                </div>
              </div>
            </button>
          ))}
          {(!sessions || sessions.length === 0) && (
            <div className="px-3 py-6 text-center text-sm text-text2">
              セッションがありません
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
