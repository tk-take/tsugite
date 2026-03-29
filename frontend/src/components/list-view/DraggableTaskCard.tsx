/**
 * ドラッグ可能なタスクカード。
 * dnd-kitのuseDraggableでTaskCardをラップし、Kanbanレーン間のドラッグ&ドロップを実現する。
 */
import { useDraggable } from "@dnd-kit/core";
import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { TaskCard } from "./TaskCard.tsx";

interface DraggableTaskCardProps {
  task: TaskSummary;
  latestSession?: SessionResponse;
  onClick: (taskId: string) => void;
  onArchive?: (taskId: string) => void;
}

export function DraggableTaskCard({
  task,
  latestSession,
  onClick,
  onArchive,
}: DraggableTaskCardProps) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: task.id,
    data: { taskId: task.id, currentStatus: task.status },
  });

  return (
    <div
      ref={setNodeRef}
      {...listeners}
      {...attributes}
      className={`w-full ${isDragging ? "opacity-50" : ""}`}
    >
      <TaskCard
        task={task}
        latestSession={latestSession}
        onClick={onClick}
        onArchive={onArchive ? () => onArchive(task.id) : undefined}
      />
    </div>
  );
}
