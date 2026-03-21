/**
 * AI対話モードのタスク作成コンポーネント。
 * Phase 1: ユーザーがテキストを入力 → Phase 2: Claude Codeセッションを起動しxtermで対話。
 * AIがタスクを作成するとWebSocketイベント(task_created)を受信し、完了オーバーレイを表示する。
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useSWRConfig } from "swr";
import { useProjects } from "../../hooks/useProjects.ts";
import { api } from "../../lib/api.ts";
import type {
  SessionResponse,
  TaskCreatedEvent,
  TaskPriority,
} from "../../lib/types.ts";
import { useWebSocket } from "../../providers.tsx";
import { TerminalPane } from "../task-view/TerminalPane.tsx";

interface InteractiveCreateProps {
  onCreated: (taskId: string) => void;
  onCancel: () => void;
  existingSession: SessionResponse | null;
  onSessionChange: (session: SessionResponse | null) => void;
}

/** input: テキスト入力フェーズ、session: AI対話フェーズ */
type Phase = "input" | "session";

export function InteractiveCreate({
  onCreated,
  onCancel,
  existingSession,
  onSessionChange,
}: InteractiveCreateProps) {
  const { mutate } = useSWRConfig();
  const { subscribe } = useWebSocket();
  const { projects } = useProjects();

  const [phase, setPhase] = useState<Phase>(
    existingSession ? "session" : "input",
  );
  const [text, setText] = useState("");
  const [session, setSession] = useState<SessionResponse | null>(
    existingSession,
  );
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [projectId, setProjectId] = useState<string | null>(null);
  const [createdTaskId, setCreatedTaskId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [starting, setStarting] = useState(false);

  const sessionIdRef = useRef(existingSession?.id ?? null);

  // Start session with initial prompt
  const handleStartSession = useCallback(async () => {
    const trimmed = text.trim();
    if (!trimmed) return;

    setStarting(true);
    try {
      const res = await api.post<SessionResponse>("/sessions/create-task", {
        initial_prompt: trimmed,
        priority,
        project_id: projectId,
      });
      setSession(res);
      sessionIdRef.current = res.id;
      onSessionChange(res);
      setPhase("session");
    } catch {
      setError("セッションの起動に失敗しました");
    } finally {
      setStarting(false);
    }
  }, [text, priority, projectId, onSessionChange]);

  // Listen for task_created WebSocket event
  useEffect(() => {
    const unsubscribe = subscribe((event) => {
      if (event.type === "task_created") {
        const data = (event as TaskCreatedEvent).data;
        if (sessionIdRef.current && data.session_id === sessionIdRef.current) {
          setCreatedTaskId(data.task_id);
        }
      }
    });
    return unsubscribe;
  }, [subscribe]);

  // Update meta
  const handlePriorityChange = useCallback(
    async (newPriority: TaskPriority) => {
      setPriority(newPriority);
      if (session) {
        await api.post(`/sessions/${session.id}/update-meta`, {
          priority: newPriority,
        });
      }
    },
    [session],
  );

  const handleProjectChange = useCallback(
    async (newProjectId: string | null) => {
      setProjectId(newProjectId);
      if (session) {
        await api.post(`/sessions/${session.id}/update-meta`, {
          project_id: newProjectId,
        });
      }
    },
    [session],
  );

  // Cancel
  const handleCancel = useCallback(async () => {
    if (session) {
      try {
        await api.post(`/sessions/${session.id}/finish`);
      } catch {
        // ignore
      }
      onSessionChange(null);
    }
    onCancel();
  }, [session, onCancel, onSessionChange]);

  // 作成のみ
  const handleCreateOnly = useCallback(async () => {
    if (!session || !createdTaskId) return;
    setActionLoading(true);
    try {
      await api.post(`/sessions/${session.id}/finish`);
    } catch {
      // ignore
    }
    onSessionChange(null);
    mutate(
      (key: unknown) =>
        typeof key === "string" &&
        (key.startsWith("/tasks") || key.startsWith("/sessions")),
    );
    onCreated(createdTaskId);
  }, [session, createdTaskId, mutate, onCreated, onSessionChange]);

  // 作成 + セッション起動
  const handleCreateAndDispatch = useCallback(async () => {
    if (!session || !createdTaskId) return;
    setActionLoading(true);
    try {
      await api.post(`/sessions/${session.id}/finish`);
    } catch {
      // ignore
    }
    try {
      await api.post(`/tasks/${createdTaskId}/dispatch`);
    } catch {
      // ignore
    }
    onSessionChange(null);
    mutate(
      (key: unknown) =>
        typeof key === "string" &&
        (key.startsWith("/tasks") || key.startsWith("/sessions")),
    );
    onCreated(createdTaskId);
  }, [session, createdTaskId, mutate, onCreated, onSessionChange]);

  if (error) {
    return (
      <div className="flex items-center justify-center h-64 text-red-500">
        {error}
      </div>
    );
  }

  // Meta controls bar (shared between phases)
  const metaControls = (
    <div className="flex items-center gap-6 px-4 py-3 border-b border-border bg-bg-warm">
      <div className="flex items-center gap-2">
        <span className="text-sm text-text2">優先度:</span>
        {(["high", "medium", "low"] as const).map((p) => (
          <label key={p} className="flex items-center gap-1 cursor-pointer">
            <input
              type="radio"
              name="priority"
              value={p}
              checked={priority === p}
              onChange={() =>
                phase === "session" ? handlePriorityChange(p) : setPriority(p)
              }
              className="accent-accent"
            />
            <span className="text-sm text-text">
              {p === "high" ? "High" : p === "medium" ? "Medium" : "Low"}
            </span>
          </label>
        ))}
      </div>
      <div className="flex items-center gap-2">
        <span className="text-sm text-text2">プロジェクト:</span>
        <select
          value={projectId ?? ""}
          onChange={(e) => {
            const val = e.target.value || null;
            if (phase === "session") {
              handleProjectChange(val);
            } else {
              setProjectId(val);
            }
          }}
          className="text-sm border border-border rounded px-2 py-1 bg-bg text-text"
        >
          <option value="">なし</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>
    </div>
  );

  // Phase 1: Input form
  if (phase === "input") {
    return (
      <div className="flex flex-col h-full">
        {metaControls}
        <div className="flex-1 p-4">
          <textarea
            className="w-full h-full border border-border rounded-lg p-3 bg-bg-card text-text resize-none focus:outline-none focus:ring-2 focus:ring-accent"
            placeholder="作成したいタスクの内容を書いてください。AIと対話しながら詳細を詰めます...（⌘+Enter で開始）"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && e.metaKey && text.trim() && !starting) {
                e.preventDefault();
                handleStartSession();
              }
            }}
          />
        </div>
        <div className="flex gap-3 justify-end px-4 py-3 border-t border-border">
          <button
            type="button"
            onClick={onCancel}
            className="px-4 py-2 text-sm text-text2 hover:text-text"
          >
            キャンセル
          </button>
          <button
            type="button"
            onClick={handleStartSession}
            disabled={!text.trim() || starting}
            className="px-4 py-2 text-sm bg-accent text-white rounded-lg hover:opacity-90 disabled:opacity-50"
          >
            {starting ? "起動中..." : "AI対話を開始"}
          </button>
        </div>
      </div>
    );
  }

  // Phase 2: Terminal session — reuse existing TerminalPane
  return (
    <div className="flex flex-col h-full">
      {metaControls}

      <div className="flex-1 min-h-0 relative">
        <TerminalPane session={session} />

        {/* Task created overlay */}
        {createdTaskId && (
          <div className="absolute inset-0 bg-black/40 flex items-center justify-center z-10">
            <div className="bg-bg-card border border-border rounded-lg p-6 shadow-xl max-w-sm w-full mx-4">
              <p className="text-text font-medium mb-4 text-center">
                タスク {createdTaskId} を作成しました
              </p>
              <div className="flex gap-3 justify-center">
                <button
                  type="button"
                  onClick={handleCreateOnly}
                  disabled={actionLoading}
                  className="px-4 py-2 text-sm border border-border rounded-lg text-text hover:bg-bg-warm disabled:opacity-50"
                >
                  作成のみ
                </button>
                <button
                  type="button"
                  onClick={handleCreateAndDispatch}
                  disabled={actionLoading}
                  className="px-4 py-2 text-sm bg-accent text-white rounded-lg hover:bg-accent/90 disabled:opacity-50"
                >
                  作成 + セッション起動
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="px-4 py-3 border-t border-border">
        <button
          type="button"
          onClick={handleCancel}
          className="text-sm text-text2 hover:text-text"
        >
          キャンセル
        </button>
      </div>
    </div>
  );
}
