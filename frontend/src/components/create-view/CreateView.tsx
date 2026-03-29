/**
 * タスク新規作成ビュー。
 * 「AI対話」と「手動入力」の2つのモードをタブで切り替える。
 * マウント時に既存のタスク作成セッションがあれば自動的にAI対話モードに切り替える。
 */
import { useCallback, useEffect, useState } from "react";
import { api } from "../../lib/api.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { DetailCreate } from "./DetailCreate.tsx";
import { FreeSession } from "./FreeSession.tsx";
import { InteractiveCreate } from "./InteractiveCreate.tsx";

type CreateMode = "interactive" | "detail" | "free";

interface CreateViewProps {
  onTaskCreated: (taskId: string) => void;
  onCancel: () => void;
}

export function CreateView({ onTaskCreated, onCancel }: CreateViewProps) {
  const [mode, setMode] = useState<CreateMode>("interactive");
  const [toast, setToast] = useState<string | null>(null);
  const [activeSession, setActiveSession] = useState<SessionResponse | null>(null);
  const [sessionChecked, setSessionChecked] = useState(false);

  // On mount: check for active task creation session → auto-switch to interactive
  useEffect(() => {
    let cancelled = false;
    async function checkExisting() {
      try {
        const res = await api.get<SessionResponse | null>(
          "/sessions/active-task-creation",
        );
        if (!cancelled && res && res.tmux_alive) {
          setActiveSession(res);
          setMode("interactive");
        }
      } catch {
        // No active session
      } finally {
        if (!cancelled) {
          setSessionChecked(true);
        }
      }
    }
    checkExisting();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleError = useCallback((message: string) => {
    setToast(message);
    setTimeout(() => setToast(null), 3000);
  }, []);

  const handleSessionChange = useCallback((session: SessionResponse | null) => {
    setActiveSession(session);
  }, []);

  return (
    <div className="h-full flex flex-col">
      <div className="px-8 pt-8">
        <h1 className="text-xl font-bold text-text mb-6">新規タスク作成</h1>
        <div className="flex gap-1 mb-6">
          <TabButton
            label="AI対話"
            active={mode === "interactive"}
            onClick={() => setMode("interactive")}
          />
          <TabButton
            label="手動入力"
            active={mode === "detail"}
            onClick={() => setMode("detail")}
          />
          <TabButton
            label="フリーセッション"
            active={mode === "free"}
            onClick={() => setMode("free")}
          />
        </div>
      </div>
      <div className="flex-1 overflow-hidden mx-8 mb-8 border border-border rounded-lg">
        {!sessionChecked && mode === "interactive" ? (
          <div className="flex items-center justify-center h-full text-text2 text-sm">
            セッションを確認中...
          </div>
        ) : mode === "interactive" ? (
          <InteractiveCreate
            onCreated={onTaskCreated}
            onCancel={onCancel}
            existingSession={activeSession}
            onSessionChange={handleSessionChange}
          />
        ) : mode === "detail" ? (
          <DetailCreate
            onCreated={onTaskCreated}
            onCancel={onCancel}
            onError={handleError}
          />
        ) : (
          <FreeSession />
        )}
      </div>

      {toast && (
        <div className="fixed top-4 right-4 bg-red-500 text-white px-4 py-2 rounded-lg shadow-lg text-sm">
          {toast}
        </div>
      )}
    </div>
  );
}

/** タブ切り替えボタンの共通コンポーネント */
function TabButton({
  label,
  active,
  onClick,
}: {
  label: string;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-4 py-2 text-sm rounded-t-lg ${
        active
          ? "bg-bg-card text-text font-medium border border-border border-b-0"
          : "text-text2 hover:text-text"
      }`}
    >
      {label}
    </button>
  );
}
