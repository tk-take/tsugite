import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../lib/api.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { DetailCreate } from "./DetailCreate.tsx";
import { InteractiveCreate } from "./InteractiveCreate.tsx";
import { QuickCreate } from "./QuickCreate.tsx";

type CreateMode = "quick" | "detail" | "interactive";

interface CreateViewProps {
  onTaskCreated: (taskId: string) => void;
  onCancel: () => void;
}

export function CreateView({ onTaskCreated, onCancel }: CreateViewProps) {
  const [mode, setMode] = useState<CreateMode>("quick");
  const [toast, setToast] = useState<string | null>(null);
  const activeSessionRef = useRef<SessionResponse | null>(null);

  // On mount: check for active task creation session → auto-switch to interactive
  useEffect(() => {
    let cancelled = false;
    async function checkExisting() {
      try {
        const res = await api.get<SessionResponse | null>(
          "/sessions/active-task-creation",
        );
        if (!cancelled && res && res.tmux_alive) {
          activeSessionRef.current = res;
          setMode("interactive");
        }
      } catch {
        // No active session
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
    activeSessionRef.current = session;
  }, []);

  if (mode === "interactive") {
    return (
      <div className="h-full flex flex-col">
        <div className="px-8 pt-8">
          <h1 className="text-xl font-bold text-text mb-6">新規タスク作成</h1>
          <div className="flex gap-1 mb-6">
            <TabButton
              label="AIに指示"
              active={false}
              onClick={() => setMode("quick")}
            />
            <TabButton
              label="手動入力"
              active={false}
              onClick={() => setMode("detail")}
            />
            <TabButton
              label="AI対話"
              active={true}
              onClick={() => setMode("interactive")}
            />
          </div>
        </div>
        <div className="flex-1 overflow-hidden mx-8 mb-8 border border-border rounded-lg">
          <InteractiveCreate
            onCreated={onTaskCreated}
            onCancel={onCancel}
            existingSession={activeSessionRef.current}
            onSessionChange={handleSessionChange}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-8">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-xl font-bold text-text mb-6">新規タスク作成</h1>

        <div className="flex gap-1 mb-6">
          <TabButton
            label="AIに指示"
            active={mode === "quick"}
            onClick={() => setMode("quick")}
          />
          <TabButton
            label="手動入力"
            active={mode === "detail"}
            onClick={() => setMode("detail")}
          />
          <TabButton
            label="AI対話"
            active={false}
            onClick={() => setMode("interactive")}
          />
        </div>

        <div className="bg-bg-card border border-border rounded-lg p-6">
          {mode === "quick" ? (
            <QuickCreate
              onCreated={onTaskCreated}
              onCancel={onCancel}
              onError={handleError}
            />
          ) : (
            <DetailCreate
              onCreated={onTaskCreated}
              onCancel={onCancel}
              onError={handleError}
            />
          )}
        </div>
      </div>

      {toast && (
        <div className="fixed top-4 right-4 bg-red-500 text-white px-4 py-2 rounded-lg shadow-lg text-sm">
          {toast}
        </div>
      )}
    </div>
  );
}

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
