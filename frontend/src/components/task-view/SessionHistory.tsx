import { useState } from "react";
import { useSWRConfig } from "swr";
import { useTaskSessions } from "../../hooks/useTaskSessions.ts";
import { api } from "../../lib/api.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { StatusBadge } from "../ui/StatusBadge.tsx";

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleString("ja-JP", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function SessionItem({
  session,
  onFinish,
  finishing,
}: {
  session: SessionResponse;
  onFinish: (id: string) => void;
  finishing: boolean;
}) {
  const canFinish =
    session.status === "running" ||
    session.status === "suspended" ||
    session.status === "stopped";

  return (
    <div className="flex items-center justify-between py-2 border-b border-border last:border-b-0">
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm text-text">
            {session.tmux_name}
          </span>
          <StatusBadge status={session.status} />
          {session.tmux_alive && (
            <span
              className="w-1.5 h-1.5 rounded-full bg-active"
              title="tmux alive"
            />
          )}
        </div>
        <div className="text-xs text-text-m mt-0.5">
          {formatDate(session.started_at)}
        </div>
      </div>
      {canFinish && (
        <button
          type="button"
          onClick={() => onFinish(session.id)}
          disabled={finishing}
          className="text-xs px-2 py-1 rounded border border-border text-text2 hover:bg-bg-warm transition-colors disabled:opacity-50"
        >
          終了
        </button>
      )}
    </div>
  );
}

export function SessionHistory({
  taskId,
  onError,
}: {
  taskId: string;
  onError: (msg: string) => void;
}) {
  const { data: sessions, isLoading } = useTaskSessions(taskId);
  const { mutate } = useSWRConfig();
  const [finishingId, setFinishingId] = useState<string | null>(null);

  async function handleFinish(sessionId: string) {
    setFinishingId(sessionId);
    try {
      await api.post(`/sessions/${sessionId}/finish`);
      mutate(
        (key: unknown) =>
          typeof key === "string" &&
          (key.startsWith("/tasks") || key.startsWith("/sessions")),
      );
    } catch {
      onError("セッションの終了に失敗しました");
    } finally {
      setFinishingId(null);
    }
  }

  if (isLoading) {
    return <div className="text-text2 text-sm py-4">読み込み中...</div>;
  }

  if (!sessions || sessions.length === 0) {
    return (
      <div className="text-text-m text-sm py-4">セッション履歴がありません</div>
    );
  }

  return (
    <div>
      {sessions.map((session) => (
        <SessionItem
          key={session.id}
          session={session}
          onFinish={handleFinish}
          finishing={finishingId === session.id}
        />
      ))}
    </div>
  );
}
