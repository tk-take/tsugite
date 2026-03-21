import type { TaskPriority } from "../../lib/types.ts";

/** 優先度ごとのアイコンと色の設定 */
const config: Record<TaskPriority, { icon: string; color: string }> = {
  high: { icon: "↑", color: "text-red-500" },
  medium: { icon: "=", color: "text-amber-500" },
  low: { icon: "↓", color: "text-blue-500" },
};

/** タスクの優先度を矢印アイコンで表示する小さなインジケーター */
export function PriorityDot({ priority }: { priority: TaskPriority }) {
  const { icon, color } = config[priority];
  return (
    <span
      className={`inline-flex items-center justify-center w-4 h-4 text-sm font-bold leading-none ${color}`}
    >
      {icon}
    </span>
  );
}
