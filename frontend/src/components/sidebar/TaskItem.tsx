/**
 * サイドバーのタスク項目。
 * タイトル + StatusBadge + 最新セッション名を表示する。
 * 選択状態ではカテゴリに応じた左ボーダー色（waiting=オレンジ, active=グリーン, other=アクセント）を表示する。
 */
import type { SessionResponse, TaskSummary } from "../../lib/types.ts";
import { StatusBadge } from "../ui/StatusBadge.tsx";

/** タスクに最新セッション情報を付与した型 */
export interface TaskWithSession extends TaskSummary {
  latestSession?: SessionResponse;
}

interface TaskItemProps {
  task: TaskWithSession;
  selected: boolean;
  category: "waiting" | "active" | "other";
  onClick: () => void;
}

/** カテゴリに応じた左ボーダー色のマッピング */
const borderColors: Record<string, string> = {
  waiting: "border-l-waiting",
  active: "border-l-active",
  other: "border-l-accent",
};

export function TaskItem({ task, selected, category, onClick }: TaskItemProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-full text-left px-3 py-2 border-l-3 transition-colors ${
        selected
          ? `${borderColors[category]} bg-bg-card shadow-sm`
          : "border-l-transparent hover:bg-bg-warm"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-medium text-sm text-text truncate">
          {task.title}
        </span>
        <StatusBadge status={task.latestSession?.status ?? "no_session"} />
      </div>
      {task.latestSession && (
        <div className="text-xs text-text2 mt-0.5 font-mono">
          {task.latestSession.tmux_name}
        </div>
      )}
    </button>
  );
}
