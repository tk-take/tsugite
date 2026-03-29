/**
 * Kanbanボードの1カラム（レーン）。
 * dnd-kitのuseDroppableでドロップ先として機能し、タスクを優先度→プロジェクト順でソート表示する。
 */
import { useDroppable } from "@dnd-kit/core";
import { useMemo } from "react";
import type {
  SessionResponse,
  TaskPriority,
  TaskSummary,
} from "../../lib/types.ts";
import { DraggableTaskCard } from "./DraggableTaskCard.tsx";

/** ソート用の優先度重み（小さいほど上に表示） */
const PRIORITY_WEIGHT: Record<TaskPriority, number> = {
  high: 0,
  medium: 1,
  low: 2,
};

interface KanbanColumnProps {
  title: string;
  status: string;
  tasks: TaskSummary[];
  latestSessionMap: Map<string, SessionResponse>;
  onTaskSelect: (taskId: string) => void;
  onArchive?: (taskId: string) => void;
}

export function KanbanColumn({
  title,
  status,
  tasks,
  latestSessionMap,
  onTaskSelect,
  onArchive,
}: KanbanColumnProps) {
  const { setNodeRef, isOver } = useDroppable({ id: status });

  const sortedTasks = useMemo(
    () =>
      [...tasks].sort((a, b) => {
        // 1. Priority
        const pw = PRIORITY_WEIGHT[a.priority] - PRIORITY_WEIGHT[b.priority];
        if (pw !== 0) return pw;
        // 2. Project (null last, then alphabetical)
        if (a.project_id !== b.project_id) {
          if (a.project_id == null) return 1;
          if (b.project_id == null) return -1;
          return a.project_id.localeCompare(b.project_id);
        }
        return 0;
      }),
    [tasks],
  );

  return (
    <div
      ref={setNodeRef}
      className={`min-w-80 flex-1 flex flex-col bg-bg-card rounded-lg border ${
        isOver ? "border-accent" : "border-transparent"
      }`}
    >
      <div className="flex items-center justify-between px-3 py-2 bg-bg-warm rounded-t-lg">
        <span className="text-sm font-semibold text-text">{title}</span>
        <span className="text-xs text-text2 bg-bg-sidebar rounded-full px-2 py-0.5">
          {tasks.length}
        </span>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-2">
        {sortedTasks.length === 0 && (
          <div className="text-xs text-text-m text-center py-4">タスクなし</div>
        )}
        {sortedTasks.map((task) => (
          <DraggableTaskCard
            key={task.id}
            task={task}
            latestSession={latestSessionMap.get(task.id)}
            onClick={onTaskSelect}
            onArchive={onArchive}
          />
        ))}
      </div>
    </div>
  );
}
