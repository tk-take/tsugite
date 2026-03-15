import { useState } from "react";
import { useTaskSessions } from "../../hooks/useTaskSessions.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { MdViewer } from "./MdViewer.tsx";
import { TaskInfoPanel } from "./TaskInfoPanel.tsx";
import { TerminalPane } from "./TerminalPane.tsx";

const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);

function selectSession(
  sessions: SessionResponse[] | undefined,
): SessionResponse | undefined {
  if (!sessions?.length) return undefined;
  const sorted = sessions
    .slice()
    .sort((a, b) => (a.started_at > b.started_at ? -1 : 1));
  // Prefer active sessions (running/suspended/stopped), fall back to latest
  return sorted.find((s) => ACTIVE_STATUSES.has(s.status)) ?? sorted[0];
}

export function TaskView({ taskId }: { taskId: string }) {
  const { data: sessions } = useTaskSessions(taskId);
  const selectedSession = selectSession(sessions);

  // MDビューワーの状態
  const [viewingFile, setViewingFile] = useState<string | null>(null);

  function handleMdLinkClick(path: string) {
    setViewingFile(path);
  }

  function handleCloseViewer() {
    setViewingFile(null);
  }

  return (
    <div className="flex h-full">
      {/* Left: TaskInfoPanel or MdViewer */}
      <div className="w-[38%] min-w-[320px] max-w-[480px] border-r border-border bg-bg-card">
        {viewingFile ? (
          <MdViewer
            filePath={viewingFile}
            onClose={handleCloseViewer}
            onLinkClick={handleMdLinkClick}
          />
        ) : (
          <TaskInfoPanel taskId={taskId} onMdLinkClick={handleMdLinkClick} />
        )}
      </div>

      {/* Right: TerminalPane */}
      <div className="flex-1">
        <TerminalPane session={selectedSession ?? null} />
      </div>
    </div>
  );
}
