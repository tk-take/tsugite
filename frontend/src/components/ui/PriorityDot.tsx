import type { TaskPriority } from "../../lib/types.ts";

const colors: Record<TaskPriority, string> = {
  high: "bg-red-500",
  medium: "bg-yellow-500",
  low: "bg-gray-400",
};

export function PriorityDot({ priority }: { priority: TaskPriority }) {
  return (
    <span className={`w-2 h-2 rounded-full inline-block ${colors[priority]}`} />
  );
}
