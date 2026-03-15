import { useMemo } from "react";
import { useConnection } from "../../hooks/useConnection.ts";
import { useSessions } from "../../hooks/useSessions.ts";
import { useTasks } from "../../hooks/useTasks.ts";
import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { SidebarHeader } from "./SidebarHeader.tsx";
import { TaskItem, type TaskWithSession } from "./TaskItem.tsx";

interface SidebarProps {
  sidebarTab: "tasks" | "list";
  selectedTaskId: string | null;
  onTabChange: (tab: "tasks" | "list") => void;
  onTaskSelect: (taskId: string) => void;
  onCreateClick: () => void;
}

function classifyTasks(tasks: TaskSummary[], sessions: SessionResponse[]) {
  const latestSessionByTask = new Map<string, SessionResponse>();
  for (const session of sessions) {
    const existing = latestSessionByTask.get(session.task_id);
    if (!existing || session.started_at > existing.started_at) {
      latestSessionByTask.set(session.task_id, session);
    }
  }

  const waiting: TaskWithSession[] = [];
  const active: TaskWithSession[] = [];
  const other: TaskWithSession[] = [];

  for (const task of tasks) {
    if (task.status === "done" || task.status === "archive") continue;
    const latestSession = latestSessionByTask.get(task.id);
    if (
      task.status === "in_progress" &&
      latestSession?.status === "suspended"
    ) {
      waiting.push({ ...task, latestSession });
    } else if (
      task.status === "in_progress" &&
      latestSession?.status === "running"
    ) {
      active.push({ ...task, latestSession });
    } else {
      other.push({ ...task, latestSession });
    }
  }

  return { waiting, active, other };
}

const connectionLabels = {
  connected: { text: "接続中", color: "bg-active" },
  reconnecting: { text: "再接続中", color: "bg-yellow-500" },
  disconnected: { text: "未接続", color: "bg-gray-400" },
} as const;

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
  category: "waiting" | "active" | "other";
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
          category={category}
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

  const { waiting, active, other } = useMemo(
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
              label="要対応"
              count={waiting.length}
              tasks={waiting}
              category="waiting"
              selectedTaskId={selectedTaskId}
              onTaskSelect={onTaskSelect}
            />
            <TaskSection
              label="実行中"
              count={active.length}
              tasks={active}
              category="active"
              selectedTaskId={selectedTaskId}
              onTaskSelect={onTaskSelect}
            />
            <TaskSection
              label="その他"
              count={other.length}
              tasks={other}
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
