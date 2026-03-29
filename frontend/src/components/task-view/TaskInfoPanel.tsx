/**
 * タスク詳細の左パネル。
 * タスクのメタ情報（ID・ステータス・優先度・タグ）、WaitingPrompt、
 * Dispatch/Resumeボタン、「タスク内容」「セッション履歴」タブを表示する。
 */
import { useCallback, useState } from "react";
import { useSWRConfig } from "swr";
import { useTask } from "../../hooks/useTask.ts";
import { useTaskSessions } from "../../hooks/useTaskSessions.ts";
import { api } from "../../lib/api.ts";
import { resolveRelativePath } from "../../lib/resolve-path.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { PriorityDot } from "../ui/PriorityDot.tsx";
import { StatusBadge } from "../ui/StatusBadge.tsx";
import { SessionHistory } from "./SessionHistory.tsx";
import { TaskContent } from "./TaskContent.tsx";
import { WaitingPrompt } from "./WaitingPrompt.tsx";

type InfoTab = "content" | "sessions";

/** エラーメッセージ用のトースト通知（3秒で自動消去） */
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
  const [resuming, setResuming] = useState(false);
  const [archiving, setArchiving] = useState(false);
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

  const hasActiveSession = sessions?.some(
    (s) =>
      s.status === "running" ||
      s.status === "suspended" ||
      s.status === "stopped",
  );

  const resumableSession = !hasActiveSession
    ? sessions
        ?.slice()
        .sort((a, b) => (a.started_at > b.started_at ? -1 : 1))
        .find(
          (s) =>
            s.claude_session_id !== null &&
            (s.status === "stopped" || s.status === "finished"),
        )
    : undefined;

  async function handleResume() {
    if (!resumableSession) return;
    setResuming(true);
    try {
      await api.post(`/sessions/${resumableSession.id}/resume`);
      mutate(
        (key: unknown) =>
          typeof key === "string" &&
          (key.startsWith("/tasks") || key.startsWith("/sessions")),
      );
    } catch {
      showError("セッションの再開に失敗しました");
    } finally {
      setResuming(false);
    }
  }

  async function handleArchive() {
    setArchiving(true);
    try {
      await api.post(`/tasks/${taskId}/archive`);
      mutate(
        (key: unknown) => typeof key === "string" && key.startsWith("/tasks"),
      );
    } catch {
      showError("アーカイブに失敗しました");
    } finally {
      setArchiving(false);
    }
  }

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
      <div className="px-4 pt-3 pb-2 border-b border-border">
        <div className="flex items-center gap-2 mb-1">
          <span className="font-mono text-sm text-text2">{task.id}</span>
          <StatusBadge status={task.status} />
          <PriorityDot priority={task.priority} />
          {task.project_id && (
            <span className="text-xs text-text2 bg-bg-warm px-1.5 py-0.5 rounded">
              {task.project_id}
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <h2 className="text-xl font-bold text-text flex-1 min-w-0 truncate">
            {task.title}
          </h2>
          <div className="flex gap-2 shrink-0">
            {!hasActiveSession && task.status !== "archive" && (
              <>
                <button
                  type="button"
                  onClick={handleDispatch}
                  disabled={dispatching || resuming || archiving}
                  className="px-4 py-1.5 rounded bg-accent text-white text-sm font-medium hover:opacity-90 transition-opacity disabled:opacity-50"
                >
                  {dispatching ? "起動中..." : "起動"}
                </button>
                {resumableSession && (
                  <button
                    type="button"
                    onClick={handleResume}
                    disabled={resuming || dispatching || archiving}
                    className="px-4 py-1.5 rounded border border-accent text-accent text-sm font-medium hover:bg-accent hover:text-white transition-colors disabled:opacity-50"
                  >
                    {resuming ? "再開中..." : "再開"}
                  </button>
                )}
              </>
            )}
            {task.status !== "archive" && (
              <button
                type="button"
                onClick={handleArchive}
                disabled={archiving || dispatching || resuming}
                className="px-4 py-1.5 rounded border border-border text-text2 text-sm font-medium hover:bg-bg-warm transition-colors disabled:opacity-50"
              >
                {archiving ? "..." : "Archive"}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* WaitingPrompt */}
      {latestSession?.status === "suspended" && (
        <WaitingPrompt session={latestSession} />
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
      <div className="flex-1 overflow-y-auto px-4 pt-2 pb-4">
        {activeTab === "content" && (
          <>
            {task.links && task.links.length > 0 && (
              <div className="mb-3 rounded border border-border bg-bg-warm px-3 py-2">
                <div className="text-xs font-medium text-text2 mb-1.5">
                  Links
                </div>
                <div className="flex flex-wrap gap-x-3 gap-y-1 text-sm">
                  {task.links.map((link) => {
                    const isExternal = /^https?:\/\//.test(link.href);
                    if (isExternal) {
                      return (
                        <a
                          key={link.href}
                          href={link.href}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-accent hover:opacity-80 underline inline-flex items-center gap-1"
                        >
                          <svg
                            className="w-3 h-3 shrink-0"
                            viewBox="0 0 16 16"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.5"
                            role="img"
                            aria-label="外部リンク"
                          >
                            <path
                              d="M6 3H3v10h10v-3M9 2h5v5M14 2L7 9"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            />
                          </svg>
                          {link.label}
                        </a>
                      );
                    }
                    const resolvedPath = task.md_relative_path
                      ? resolveRelativePath(link.href, task.md_relative_path)
                      : null;
                    return (
                      <button
                        key={link.href}
                        type="button"
                        onClick={() => {
                          if (resolvedPath && onMdLinkClick)
                            onMdLinkClick(resolvedPath);
                        }}
                        className="text-accent hover:opacity-80 underline inline-flex items-center gap-1"
                      >
                        <svg
                          className="w-3 h-3 shrink-0"
                          viewBox="0 0 16 16"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          role="img"
                          aria-label="ファイル"
                        >
                          <path
                            d="M4 2h8l2 2v10H2V2h2z"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </svg>
                        {link.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
            <TaskContent
              body={task.body}
              onLinkClick={onMdLinkClick}
              baseMdPath={task.md_relative_path ?? undefined}
            />
          </>
        )}
        {activeTab === "sessions" && (
          <SessionHistory taskId={taskId} onError={showError} />
        )}
      </div>
    </div>
  );
}
