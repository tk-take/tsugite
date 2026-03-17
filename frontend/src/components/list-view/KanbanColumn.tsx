import { useDroppable } from "@dnd-kit/core";
import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { DraggableTaskCard } from "./DraggableTaskCard.tsx";

interface KanbanColumnProps {
  title: string;
  status: string;
  tasks: TaskSummary[];
  latestSessionMap: Map<string, SessionResponse>;
  onTaskSelect: (taskId: string) => void;
}

export function KanbanColumn({
  title,
  status,
  tasks,
  latestSessionMap,
  onTaskSelect,
}: KanbanColumnProps) {
  const { setNodeRef, isOver } = useDroppable({ id: status });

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
        {tasks.length === 0 && (
          <div className="text-xs text-text-m text-center py-4">タスクなし</div>
        )}
        {tasks.map((task) => (
          <DraggableTaskCard
            key={task.id}
            task={task}
            latestSession={latestSessionMap.get(task.id)}
            onClick={onTaskSelect}
          />
        ))}
      </div>
    </div>
  );
}
