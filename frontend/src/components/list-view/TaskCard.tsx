import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { PriorityDot } from "../ui/PriorityDot.tsx";
import { StatusBadge } from "../ui/StatusBadge.tsx";
import { Tag } from "../ui/Tag.tsx";

interface TaskCardProps {
  task: TaskSummary;
  latestSession?: SessionResponse;
  onClick: (taskId: string) => void;
}

export function TaskCard({ task, latestSession, onClick }: TaskCardProps) {
  const isSuspended = latestSession?.status === "suspended";

  return (
    <button
      type="button"
      className="w-full bg-bg-card rounded-lg border border-border p-4 text-left cursor-pointer hover:shadow-md transition-shadow"
      onClick={() => onClick(task.id)}
    >
      <div className="flex items-center gap-2 mb-2">
        <PriorityDot priority={task.priority} />
        <span className="font-bold text-text truncate flex-1">
          {task.title}
        </span>
      </div>

      <div className="flex items-center gap-2 mb-3">
        <span className="font-mono text-xs text-text2">{task.id}</span>
        <StatusBadge status={task.status} />
      </div>

      {isSuspended && (
        <div className="bg-waiting-bg text-waiting text-sm px-3 py-2 rounded mb-3">
          AIからの応答待ち -- ターミナルを確認してください
        </div>
      )}

      {task.tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {task.tags.map((tag) => (
            <Tag key={tag} label={tag} />
          ))}
        </div>
      )}
    </button>
  );
}
