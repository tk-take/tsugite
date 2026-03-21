/**
 * タスクビュー全体。左右リサイズ可能な分割レイアウト。
 * 左パネル: TaskInfoPanel または MdViewer（MDリンクをクリック時に切り替え）
 * 右パネル: TerminalPane（xterm.jsによるターミナル表示）
 */
import { useRef, useState } from "react";
import { useResizable } from "../../hooks/useResizable.ts";
import { useTaskSessions } from "../../hooks/useTaskSessions.ts";
import type { SessionResponse } from "../../lib/types.ts";
import { MdViewer } from "./MdViewer.tsx";
import { TaskInfoPanel } from "./TaskInfoPanel.tsx";
import { TerminalPane } from "./TerminalPane.tsx";

const ACTIVE_STATUSES = new Set(["running", "suspended", "stopped"]);

/** アクティブなセッション（running/suspended/stopped）を優先して選択し、なければ最新のセッションを返す */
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

  const containerRef = useRef<HTMLDivElement>(null);
  const { width: leftWidth, handleMouseDown } = useResizable({
    minWidth: 320,
    maxWidth: 1200,
    containerRef,
  });

  // MDビューワーの状態
  const [viewingFile, setViewingFile] = useState<string | null>(null);

  function handleMdLinkClick(path: string) {
    setViewingFile(path);
  }

  function handleCloseViewer() {
    setViewingFile(null);
  }

  return (
    <div ref={containerRef} className="flex h-full">
      {/* Left: TaskInfoPanel or MdViewer */}
      <div
        className="shrink-0 overflow-hidden border-r border-border bg-bg-card"
        style={{ width: leftWidth }}
      >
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

      {/* Resize handle */}
      <div
        className="shrink-0 w-1.5 cursor-col-resize bg-transparent hover:bg-border active:bg-accent transition-colors"
        onMouseDown={handleMouseDown}
      />

      {/* Right: TerminalPane */}
      <div className="flex-1 min-w-0">
        <TerminalPane session={selectedSession ?? null} />
      </div>
    </div>
  );
}
