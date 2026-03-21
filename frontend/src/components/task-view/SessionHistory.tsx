/**
 * セッション履歴リスト。
 * タスクに紐づくClaude Codeセッションの一覧を表示し、終了・再開の操作を提供する。
 */
import { useState } from "react";
import { useSWRConfig } from "swr";
import { useTaskSessions } from "../../hooks/useTaskSessions.ts";
import { api } from "../../lib/api.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { StatusBadge } from "../ui/StatusBadge.tsx";

/** 日付文字列を「MM/DD HH:mm」形式にフォーマット */
function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleString("ja-JP", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** 個別セッションの表示行。tmux名・ステータス・開始日時・終了/再開ボタンを表示 */
function SessionItem({
  session,
  onFinish,
  finishing,
  onResume,
  resumingId,
  canResume,
}: {
  session: SessionResponse;
  onFinish: (id: string) => void;
  finishing: boolean;
  onResume: (id: string) => void;
  resumingId: string | null;
  canResume: boolean;
}) {
  const canFinish =
    session.status === "running" ||
    session.status === "suspended" ||
    session.status === "stopped";

  const showResume =
    canResume &&
    session.claude_session_id !== null &&
    (session.status === "stopped" || session.status === "finished");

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
      <div className="flex items-center gap-1">
        {showResume && (
          <button
            type="button"
            onClick={() => onResume(session.id)}
            disabled={resumingId !== null}
            className="text-xs px-2 py-1 rounded border border-accent text-accent hover:bg-accent hover:text-white transition-colors disabled:opacity-50"
          >
            {resumingId === session.id ? "再開中..." : "再開"}
          </button>
        )}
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
  const [resumingId, setResumingId] = useState<string | null>(null);

  const hasActiveSession = sessions?.some(
    (s) =>
      s.status === "running" ||
      s.status === "suspended" ||
      s.status === "stopped",
  );

  async function handleResume(sessionId: string) {
    setResumingId(sessionId);
    try {
      await api.post(`/sessions/${sessionId}/resume`);
      mutate(
        (key: unknown) =>
          typeof key === "string" &&
          (key.startsWith("/tasks") || key.startsWith("/sessions")),
      );
    } catch {
      onError("セッションの再開に失敗しました");
    } finally {
      setResumingId(null);
    }
  }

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
          onResume={handleResume}
          resumingId={resumingId}
          canResume={!hasActiveSession}
        />
      ))}
    </div>
  );
}
