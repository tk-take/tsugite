import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { PriorityDot } from "../ui/PriorityDot.tsx";
import { StatusBadge } from "../ui/StatusBadge.tsx";

interface TaskCardProps {
  task: TaskSummary;
  latestSession?: SessionResponse;
  onClick: (taskId: string) => void;
  onArchive?: () => void;
}

/**
 * Kanbanボード上のタスクカード。
 * 優先度・タイトル・ステータス・プロジェクトを表示し、suspendedの場合は応答待ちメッセージを表示する。
 */
export function TaskCard({
  task,
  latestSession,
  onClick,
  onArchive,
}: TaskCardProps) {
  const isSuspended = latestSession?.status === "suspended";

  return (
    <div className="group relative w-full">
      <button
        type="button"
        className="w-full bg-bg-card rounded-lg border border-border px-3 py-2 text-left cursor-pointer hover:shadow-md transition-shadow"
        onClick={() => onClick(task.id)}
      >
        <div className="flex items-center gap-1.5 mb-1">
          <PriorityDot priority={task.priority} />
          <span className="font-bold text-text truncate flex-1 pr-14">
            {task.title}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <StatusBadge status={task.status} />
          {task.project_id && (
            <span className="text-xs text-text2 bg-bg-warm rounded px-1.5 py-0.5">
              {task.project_id}
            </span>
          )}
        </div>

        {isSuspended && (
          <div className="bg-waiting-bg text-waiting text-sm px-2 py-1.5 rounded mt-1.5">
            AIからの応答待ち -- ターミナルを確認してください
          </div>
        )}
      </button>
      {onArchive && (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onArchive();
          }}
          className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 text-text-m hover:text-text transition-opacity text-xs px-1.5 py-0.5 rounded hover:bg-bg-warm"
          title="Archive"
        >
          Archive
        </button>
      )}
    </div>
  );
}
