import { useCallback, useState } from "react";
import { useSWRConfig } from "swr";
import { useTask } from "../../hooks/useTask.ts";
import { useTaskSessions } from "../../hooks/useTaskSessions.ts";
import { api } from "../../lib/api.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { PriorityDot } from "../ui/PriorityDot.tsx";
import { StatusBadge } from "../ui/StatusBadge.tsx";
import { Tag } from "../ui/Tag.tsx";
import { SessionHistory } from "./SessionHistory.tsx";
import { TaskContent } from "./TaskContent.tsx";
import { WaitingPrompt } from "./WaitingPrompt.tsx";

type InfoTab = "content" | "sessions";

function Toast({ message, onClose }: { message: string; onClose: () => void }) {
  return (
    <div className="fixed top-4 right-4 bg-bg-card border border-border shadow-lg rounded px-4 py-3 text-sm text-waiting z-50">
      <div className="flex items-center gap-2">
        <span>{message}</span>
        <button
          type="button"
          onClick={onClose}
          className="text-text-m hover:text-text"
        >
          ×
        </button>
      </div>
    </div>
  );
}

interface TaskInfoPanelProps {
  taskId: string;
  onMdLinkClick?: (path: string) => void;
}

export function TaskInfoPanel({ taskId, onMdLinkClick }: TaskInfoPanelProps) {
  const { data: task, error, isLoading } = useTask(taskId);
  const { data: sessions } = useTaskSessions(taskId);
  const { mutate } = useSWRConfig();
  const [activeTab, setActiveTab] = useState<InfoTab>("content");
  const [dispatching, setDispatching] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const showError = useCallback((msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg(null), 3000);
  }, []);

  if (isLoading) {
    return <div className="p-4 text-text2 text-sm">読み込み中...</div>;
  }

  if (error || !task) {
    return (
      <div className="p-4 text-waiting text-sm">タスクが見つかりません</div>
    );
  }

  const latestSession = sessions
    ?.slice()
    .sort((a, b) => (a.started_at > b.started_at ? -1 : 1))[0] as
    | SessionResponse
    | undefined;

  const hasActiveSession =
    latestSession?.status === "running" ||
    latestSession?.status === "suspended";

  async function handleDispatch() {
    setDispatching(true);
    try {
      await api.post(`/tasks/${taskId}/dispatch`);
      mutate(
        (key: unknown) =>
          typeof key === "string" &&
          (key.startsWith("/tasks") || key.startsWith("/sessions")),
      );
    } catch {
      showError("Dispatchに失敗しました");
    } finally {
      setDispatching(false);
    }
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {toastMsg && (
        <Toast message={toastMsg} onClose={() => setToastMsg(null)} />
      )}

      {/* Header */}
      <div className="p-4 border-b border-border">
        <div className="flex items-center gap-2 mb-1">
          <span className="font-mono text-sm text-text2">{task.id}</span>
          <StatusBadge status={task.status} />
          <PriorityDot priority={task.priority} />
        </div>
        <h2 className="text-xl font-bold text-text mb-2">{task.title}</h2>
        {task.tags.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {task.tags.map((tag) => (
              <Tag key={tag} label={tag} />
            ))}
          </div>
        )}
      </div>

      {/* WaitingPrompt */}
      {latestSession?.status === "suspended" && (
        <WaitingPrompt session={latestSession} />
      )}

      {/* Dispatch button */}
      {!hasActiveSession && (
        <div className="px-4 py-2 border-b border-border">
          <button
            type="button"
            onClick={handleDispatch}
            disabled={dispatching}
            className="w-full py-2 rounded bg-accent text-white text-sm font-medium hover:opacity-90 transition-opacity disabled:opacity-50"
          >
            {dispatching ? "起動中..." : "セッションを起動"}
          </button>
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-border">
        <button
          type="button"
          onClick={() => setActiveTab("content")}
          className={`px-4 py-2 text-sm transition-colors ${
            activeTab === "content"
              ? "text-text border-b-2 border-accent font-medium"
              : "text-text2 hover:text-text"
          }`}
        >
          タスク内容
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("sessions")}
          className={`px-4 py-2 text-sm transition-colors ${
            activeTab === "sessions"
              ? "text-text border-b-2 border-accent font-medium"
              : "text-text2 hover:text-text"
          }`}
        >
          セッション履歴
        </button>
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-y-auto p-4">
        {activeTab === "content" && (
          <TaskContent
            body={task.body}
            onLinkClick={onMdLinkClick}
            baseMdPath={task.md_relative_path ?? undefined}
          />
        )}
        {activeTab === "sessions" && (
          <SessionHistory taskId={taskId} onError={showError} />
        )}
      </div>
    </div>
  );
}
