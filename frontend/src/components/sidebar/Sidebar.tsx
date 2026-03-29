/**
 * サイドバー全体。
 * in_progressタスクを「セッション中」「セッションなし」に分類して表示する。
 * 下部にWebSocket接続状態インジケーターを表示する。
 */
import { useMemo } from "react";
import { useConnection } from "../../hooks/useConnection.ts";
import { useSessions } from "../../hooks/useSessions.ts";
import { useTasks } from "../../hooks/useTasks.ts";
import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { SidebarHeader } from "./SidebarHeader.tsx";
import { TaskItem, type TaskWithSession } from "./TaskItem.tsx";

interface SidebarProps {
  sidebarTab: "tasks" | "list" | "files";
  selectedTaskId: string | null;
  onTabChange: (tab: "tasks" | "list" | "files") => void;
  onTaskSelect: (taskId: string) => void;
  onCreateClick: () => void;
}

/**
 * タスクをtmuxセッションの有無で分類する。
 * tmuxありグループ: suspended/stoppedが上（要対応）、runningが下。
 * tmuxなしグループ: updated_at降順。
 */
function classifyTasks(tasks: TaskSummary[], sessions: SessionResponse[]) {
  const latestSessionByTask = new Map<string, SessionResponse>();
  for (const session of sessions) {
    if (!session.task_id) continue;
    const existing = latestSessionByTask.get(session.task_id);
    if (!existing || session.started_at > existing.started_at) {
      latestSessionByTask.set(session.task_id, session);
    }
  }

  const withTmux: TaskWithSession[] = [];
  const withoutTmux: TaskWithSession[] = [];

  for (const task of tasks) {
    if (task.status !== "in_progress") continue;
    const latestSession = latestSessionByTask.get(task.id);
    if (latestSession?.tmux_alive) {
      withTmux.push({ ...task, latestSession });
    } else {
      withoutTmux.push({ ...task, latestSession });
    }
  }

  // tmux ありグループ: suspended/stopped が上(status_changed_at昇順)、running が下
  withTmux.sort((a, b) => {
    const aIsRunning = a.latestSession?.status === "running" ? 1 : 0;
    const bIsRunning = b.latestSession?.status === "running" ? 1 : 0;
    if (aIsRunning !== bIsRunning) return aIsRunning - bIsRunning;
    // 同グループ内: status_changed_at 昇順
    const aTime = a.latestSession?.status_changed_at ?? "";
    const bTime = b.latestSession?.status_changed_at ?? "";
    return aTime.localeCompare(bTime);
  });

  // tmux なしグループ: updated_at 降順
  withoutTmux.sort((a, b) => b.updated_at.localeCompare(a.updated_at));

  return { withTmux, withoutTmux };
}

const connectionLabels = {
  connected: { text: "接続中", color: "bg-active" },
  reconnecting: { text: "再接続中", color: "bg-yellow-500" },
  disconnected: { text: "未接続", color: "bg-gray-400" },
} as const;

/** タスクのカテゴリに応じて左ボーダー色を決定するための分類 */
function getItemCategory(
  task: TaskWithSession,
  sectionCategory: "tmux" | "other",
): "waiting" | "active" | "other" {
  if (sectionCategory === "other") return "other";
  // tmux セクション: running → active, それ以外(suspended/stopped) → waiting
  return task.latestSession?.status === "running" ? "active" : "waiting";
}

/** サイドバー内のタスクセクション（「セッション中」「セッションなし」等のグループ） */
function TaskSection({
  label,
  count,
  tasks,
  category,
  selectedTaskId,
  onTaskSelect,
}: {
  label: string;
  count: number;
  tasks: TaskWithSession[];
  category: "tmux" | "other";
  selectedTaskId: string | null;
  onTaskSelect: (taskId: string) => void;
}) {
  if (tasks.length === 0) return null;
  return (
    <div className="mb-2">
      <div className="flex items-center justify-between px-4 py-1.5">
        <span className="text-xs font-medium text-text2">{label}</span>
        <span className="text-xs text-text-m">{count}</span>
      </div>
      {tasks.map((task) => (
        <TaskItem
          key={task.id}
          task={task}
          selected={task.id === selectedTaskId}
          category={getItemCategory(task, category)}
          onClick={() => onTaskSelect(task.id)}
        />
      ))}
    </div>
  );
}

export function Sidebar({
  sidebarTab,
  selectedTaskId,
  onTabChange,
  onTaskSelect,
  onCreateClick,
}: SidebarProps) {
  const {
    data: tasks,
    error: tasksError,
    isLoading: tasksLoading,
  } = useTasks();
  const { data: sessions } = useSessions();
  const connectionStatus = useConnection();

  const { withTmux, withoutTmux } = useMemo(
    () => classifyTasks(tasks ?? [], sessions ?? []),
    [tasks, sessions],
  );

  const connLabel = connectionLabels[connectionStatus];

  return (
    <div className="w-[272px] min-w-[272px] bg-bg-sidebar flex flex-col h-screen border-r border-border">
      <SidebarHeader
        sidebarTab={sidebarTab}
        onTabChange={onTabChange}
        onCreateClick={onCreateClick}
      />

      <div className="flex-1 overflow-y-auto">
        {tasksLoading && (
          <div className="px-4 py-8 text-center text-text2 text-sm">
            読み込み中...
          </div>
        )}
        {tasksError && (
          <div className="px-4 py-8 text-center text-waiting text-sm">
            タスクの取得に失敗しました
          </div>
        )}
        {!tasksLoading && !tasksError && tasks?.length === 0 && (
          <div className="px-4 py-8 text-center text-text2 text-sm">
            タスクがありません
          </div>
        )}
        {!tasksLoading && !tasksError && (
          <>
            <TaskSection
              label="セッション中"
              count={withTmux.length}
              tasks={withTmux}
              category="tmux"
              selectedTaskId={selectedTaskId}
              onTaskSelect={onTaskSelect}
            />
            <TaskSection
              label="セッションなし"
              count={withoutTmux.length}
              tasks={withoutTmux}
              category="other"
              selectedTaskId={selectedTaskId}
              onTaskSelect={onTaskSelect}
            />
          </>
        )}
      </div>

      <div className="px-4 py-2 border-t border-border flex items-center gap-2">
        <span className={`w-2 h-2 rounded-full ${connLabel.color}`} />
        <span className="text-xs text-text2">{connLabel.text}</span>
      </div>
    </div>
  );
}
